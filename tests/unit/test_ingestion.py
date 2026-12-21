from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, local

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from sentinel.database.base import Base
from sentinel.database import models  # noqa: F401
from sentinel.database.models import IngestionBatch
from sentinel.ingestion.batch_ids import make_idempotency_key
from sentinel.ingestion.errors import (
    IngestionError,
    IngestionPersistenceError,
    InvalidDatasetName,
    RawIntegrityError,
    RawStorageError,
)
from sentinel.ingestion.raw_storage import RawStorage
from sentinel.ingestion.service import IngestionService


@pytest.fixture
def ingestion(tmp_path):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    service = IngestionService(factory, tmp_path / "data")
    yield service, factory, tmp_path
    engine.dispose()


def test_csv_ingestion_preserves_bytes_and_persists_metadata(ingestion):
    service, factory, tmp_path = ingestion
    content = b"id,value\n1,alpha\n2,beta\n"
    source = tmp_path / "input.csv"
    source.write_bytes(content)

    result = service.ingest_csv(source, "observations", chunksize=1)

    assert result.status == "SUCCEEDED"
    assert result.record_count == 2
    assert result.checksum == hashlib.sha256(content).hexdigest()
    stored = tmp_path / "data" / result.raw_uri
    assert stored.read_bytes() == content
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch is not None
        assert batch.file_size_bytes == len(content)
        assert batch.original_file_name == "input.csv"
        assert batch.schema_metadata["columns"] == ["id", "value"]
        assert batch.completed_at is not None


def test_empty_and_chunked_large_csv(ingestion):
    service, _factory, tmp_path = ingestion
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    result = service.ingest_csv(empty, "empty")
    assert result.status == "SUCCEEDED" and result.record_count == 0

    large = tmp_path / "large.csv"
    large.write_text("id,value\n" + "".join(f"{i},x\n" for i in range(20_000)), encoding="utf-8")
    result = service.ingest_csv(large, "large", chunksize=127)
    assert result.status == "SUCCEEDED" and result.record_count == 20_000


def test_malformed_csv_is_retained_and_failed_in_metadata(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "malformed.csv"
    source.write_bytes(b"a,b\n1,2\n3,4,5\n")
    result = service.ingest_csv(source, "malformed")
    assert result.status == "FAILED_PERMANENT"
    assert result.raw_uri
    assert (tmp_path / "data" / result.raw_uri).read_bytes() == source.read_bytes()
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
    assert batch.status == "FAILED_PERMANENT" and batch.error_summary


def test_wrong_extension_fails_before_reading(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "input.txt"
    source.write_text("a,b")
    result = service.ingest_csv(source, "dataset")
    assert result.status == "FAILED_PERMANENT"
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch is not None and batch.sha256 is None


def test_invalid_csv_encoding_is_recorded_as_permanent_failure(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "encoding.csv"
    source.write_bytes(b"id\n1\n")
    result = service.ingest_csv(source, "bad_encoding", encoding="sentinel-unknown-encoding")
    assert result.status == "FAILED_PERMANENT"
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch.error_summary and "encoding" in batch.error_summary.lower()


def test_duplicate_request_reuses_original_batch(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "first.csv"
    source.write_bytes(b"id\n1\n")
    first = service.ingest_csv(source, "same")
    other_name = tmp_path / "renamed.csv"
    other_name.write_bytes(source.read_bytes())
    second = service.ingest_csv(other_name, "same")
    assert first.batch_id == second.batch_id
    assert second.reused is True
    with factory() as session:
        assert len(session.scalars(select(IngestionBatch)).all()) == 1


@pytest.mark.parametrize(
    ("filename", "content", "count", "format_name"),
    [
        ("object.json", b'{"id": 1, "name": "a"}', 1, "object"),
        ("array.json", b'[{"id": 1}, {"id": 2}]', 2, "array"),
        ("events.jsonl", b'{"id":1}\n{"id":2}\n', 2, "jsonl"),
    ],
)
def test_json_formats_are_counted_and_preserved(ingestion, filename, content, count, format_name):
    service, factory, tmp_path = ingestion
    source = tmp_path / filename
    source.write_bytes(content)
    result = service.ingest_json(source, "json_data")
    assert result.status == "SUCCEEDED" and result.record_count == count
    assert (tmp_path / "data" / result.raw_uri).read_bytes() == content
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch.detected_json_format == format_name


@pytest.mark.parametrize("content", [b"", b"{bad json}", b"null", b'{"ok":1}\n{bad}\n'])
def test_invalid_json_is_not_silently_dropped(ingestion, content):
    service, factory, tmp_path = ingestion
    source = tmp_path / "invalid.json"
    source.write_bytes(content)
    result = service.ingest_json(source, "invalid")
    assert result.status == "FAILED_PERMANENT"
    assert result.error
    with factory() as session:
        assert session.get(IngestionBatch, result.batch_id).status == "FAILED_PERMANENT"


def test_jsonl_detection_depends_on_extension(ingestion):
    service, _factory, tmp_path = ingestion
    source = tmp_path / "lines.ndjson"
    source.write_text('{"ok":true}\n', encoding="utf-8")
    assert service.ingest_json(source, "ndjson").status == "SUCCEEDED"


def test_json_and_jsonl_extensions_do_not_share_incompatible_idempotency(ingestion):
    service, _factory, tmp_path = ingestion
    jsonl = tmp_path / "records.jsonl"
    json_file = tmp_path / "same-bytes.json"
    payload = b'{"id":1}\n'
    jsonl.write_bytes(payload)
    json_file.write_bytes(payload)
    line_result = service.ingest_json(jsonl, "format_identity")
    object_result = service.ingest_json(json_file, "format_identity")
    assert line_result.status == "SUCCEEDED"
    assert object_result.status == "SUCCEEDED"
    assert line_result.batch_id != object_result.batch_id


@pytest.mark.parametrize("filename", ["later.json", "later.jsonl"])
def test_json_schema_unions_fields_from_later_records(ingestion, filename):
    service, factory, tmp_path = ingestion
    source = tmp_path / filename
    if filename.endswith(".jsonl"):
        source.write_text('{"first":1}\n{"later":2}\n', encoding="utf-8")
    else:
        source.write_text('[{"first":1},{"later":2}]', encoding="utf-8")
    result = service.ingest_json(source, "schema_union")
    assert result.status == "SUCCEEDED"
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch.schema_metadata["columns"] == ["first", "later"]
        assert batch.schema_metadata["mixed_record_types"] is False


def test_json_schema_marks_inconsistent_record_types(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "mixed.json"
    source.write_text('[{"id":1},["not an object"]]', encoding="utf-8")
    result = service.ingest_json(source, "mixed")
    assert result.status == "SUCCEEDED" and result.record_count == 2
    with factory() as session:
        batch = session.get(IngestionBatch, result.batch_id)
        assert batch.schema_metadata["mixed_record_types"] is True
        assert batch.schema_metadata["item_types"] == ["dict", "list"]


def test_large_json_array_is_streamed_record_by_record(tmp_path):
    from sentinel.ingestion.json_reader import inspect_json

    source = tmp_path / "large.json"
    with source.open("w", encoding="utf-8") as stream:
        stream.write("[")
        for i in range(60_000):
            if i:
                stream.write(",")
            stream.write('{"id":')
            stream.write(str(i))
            stream.write(",\"later\":true}" if i == 59_999 else "}")
        stream.write("]")
    count, kind, metadata = inspect_json(source, False, max_record_bytes=1024)
    assert (count, kind) == (60_000, "array")
    assert metadata["columns"] == ["id", "later"]


def test_json_object_size_limit_is_actionable(tmp_path):
    from sentinel.ingestion.json_reader import inspect_json

    source = tmp_path / "large-object.json"
    source.write_text('{"payload":"' + ("x" * 200) + '"}', encoding="utf-8")
    with pytest.raises(IngestionError, match="configured 64-byte limit"):
        inspect_json(source, False, max_record_bytes=64)


def test_json_array_rejects_trailing_comma_without_truncation(tmp_path):
    from sentinel.ingestion.json_reader import inspect_json

    source = tmp_path / "trailing.json"
    source.write_text('[{"id":1},]', encoding="utf-8")
    with pytest.raises(IngestionError, match="trailing comma"):
        inspect_json(source, False)


def test_storage_refuses_unsafe_dataset_and_existing_batch(tmp_path):
    storage = RawStorage(tmp_path / "data")
    source = tmp_path / "x.csv"
    source.write_bytes(b"x\n1\n")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with pytest.raises(InvalidDatasetName):
        storage.store(source, "csv", "../escape", "batch-id", digest)
    storage.store(source, "csv", "safe", "batch-id", digest)
    assert storage.store(source, "csv", "safe", "batch-id", digest).endswith("original.csv")


def test_raw_collision_preserves_original_bytes(tmp_path):
    storage = RawStorage(tmp_path / "data")
    source = tmp_path / "x.csv"
    original = b"id\n1\n"
    source.write_bytes(original)
    digest = hashlib.sha256(original).hexdigest()
    uri = storage.store(source, "csv", "safe", "fixed-id", digest)
    source.write_bytes(b"id\n2\n")
    with pytest.raises(RawIntegrityError):
        storage.store(source, "csv", "safe", "fixed-id", hashlib.sha256(source.read_bytes()).hexdigest())
    assert (tmp_path / "data" / uri).read_bytes() == original


def test_stale_incoming_file_is_removed_before_safe_restage(tmp_path):
    storage = RawStorage(tmp_path / "data")
    source = tmp_path / "x.csv"
    source.write_bytes(b"id\n7\n")
    batch_dir = tmp_path / "data" / "raw" / "csv" / "safe" / "fixed-id"
    batch_dir.mkdir(parents=True)
    stale = batch_dir / ".incoming-abandoned"
    stale.write_bytes(b"partial")
    uri = storage.store(source, "csv", "safe", "fixed-id", hashlib.sha256(source.read_bytes()).hexdigest())
    assert not stale.exists()
    assert (tmp_path / "data" / uri).read_bytes() == source.read_bytes()
    orphaned_link_stage = batch_dir / ".incoming-after-link"
    orphaned_link_stage.write_bytes(source.read_bytes())
    storage.store(source, "csv", "safe", "fixed-id", hashlib.sha256(source.read_bytes()).hexdigest())
    assert not orphaned_link_stage.exists()


def test_expired_processing_batch_recovers_interrupted_staging(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "interrupted.csv"
    content = b"id\n42\n"
    source.write_bytes(content)
    checksum = hashlib.sha256(content).hexdigest()
    key = make_idempotency_key("csv", "interrupted", checksum)
    batch_id = "c5b8a5a8-8c86-4577-8e7a-7b74687435b5"
    with factory.begin() as session:
        from sentinel.ingestion.repository import ensure_dataset

        data_source, dataset = ensure_dataset(session, "interrupted")
        session.add(
            IngestionBatch(
                id=batch_id,
                source_id=data_source.id,
                dataset_id=dataset.id,
                status="PROCESSING",
                file_format="csv",
                file_size_bytes=len(content),
                sha256=checksum,
                idempotency_key=key,
                attempt_count=1,
                lease_token="expired-worker",
                lease_expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
            )
        )
    batch_dir = tmp_path / "data" / "raw" / "csv" / "interrupted" / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / ".incoming-abandoned").write_bytes(b"partial bytes")

    result = service.ingest_csv(source, "interrupted")
    assert result.batch_id == batch_id and result.status == "SUCCEEDED"
    assert not (batch_dir / ".incoming-abandoned").exists()
    assert (batch_dir / "original.csv").read_bytes() == content


def test_unclaimed_pending_batch_recovers_interrupted_before_claim(ingestion):
    service, factory, tmp_path = ingestion
    source = tmp_path / "pending.csv"
    content = b"id\n11\n"
    source.write_bytes(content)
    checksum = hashlib.sha256(content).hexdigest()
    key = make_idempotency_key("csv", "pending", checksum)
    batch_id = "e118bb5b-5a08-4c80-a646-d14d109a57b2"
    with factory.begin() as session:
        from sentinel.ingestion.repository import ensure_dataset

        data_source, dataset = ensure_dataset(session, "pending")
        session.add(
            IngestionBatch(
                id=batch_id,
                source_id=data_source.id,
                dataset_id=dataset.id,
                status="PENDING",
                file_format="csv",
                file_size_bytes=len(content),
                sha256=checksum,
                idempotency_key=key,
            )
        )
    batch_dir = tmp_path / "data" / "raw" / "csv" / "pending" / batch_id
    batch_dir.mkdir(parents=True)
    (batch_dir / ".incoming-interrupted-before-claim").write_bytes(b"partial")

    result = service.ingest_csv(source, "pending")
    assert result.batch_id == batch_id and result.status == "SUCCEEDED"
    assert (batch_dir / "original.csv").read_bytes() == content
    assert not list(batch_dir.glob(".incoming-*"))


def test_retry_after_storage_failure_reuses_batch_and_records_attempt(ingestion, monkeypatch):
    service, factory, tmp_path = ingestion
    source = tmp_path / "retry.csv"
    source.write_bytes(b"id\n8\n")
    store = service.storage.store
    calls = 0

    def fail_once(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RawStorageError("temporary disk error")
        return store(*args, **kwargs)

    monkeypatch.setattr(service.storage, "store", fail_once)
    failed = service.ingest_csv(source, "retry_storage")
    assert failed.status == "FAILED_RETRYABLE"
    succeeded = service.ingest_csv(source, "retry_storage")
    assert succeeded.batch_id == failed.batch_id and succeeded.status == "SUCCEEDED"
    with factory() as session:
        batch = session.get(IngestionBatch, succeeded.batch_id)
        assert batch.attempt_count == 2
        assert len(batch.attempt_history) == 1


def test_retry_limit_transitions_batch_to_permanent_failure(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'retry-limit.db').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    service = IngestionService(factory, tmp_path / "data", max_attempts=2)
    source = tmp_path / "retry-limit.csv"
    source.write_text("id\n1\n", encoding="utf-8")
    monkeypatch.setattr(
        service.storage,
        "store",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RawStorageError("disk unavailable")),
    )
    first = service.ingest_csv(source, "retry_limit")
    second = service.ingest_csv(source, "retry_limit")
    third = service.ingest_csv(source, "retry_limit")
    assert first.batch_id == second.batch_id == third.batch_id
    assert first.status == second.status == "FAILED_RETRYABLE"
    assert third.status == "FAILED_PERMANENT"
    with factory() as session:
        batch = session.get(IngestionBatch, third.batch_id)
        assert batch.attempt_count == 2 and "Maximum ingestion attempts" in batch.error_summary
    engine.dispose()


def test_retry_after_database_failure_post_publication_reuses_verified_raw(ingestion, monkeypatch):
    service, factory, tmp_path = ingestion
    source = tmp_path / "retry-db.csv"
    content = b"id\n9\n"
    source.write_bytes(content)
    set_stored = service._set_stored
    fail_once = True

    def fail_after_copy(batch_id, token, raw_uri):
        nonlocal fail_once
        if fail_once:
            fail_once = False
            raise IngestionPersistenceError("temporary database error after raw publish")
        set_stored(batch_id, token, raw_uri)

    monkeypatch.setattr(service, "_set_stored", fail_after_copy)
    first = service.ingest_csv(source, "retry_db")
    assert first.status == "FAILED_RETRYABLE" and first.raw_uri
    raw = tmp_path / "data" / first.raw_uri
    assert raw.read_bytes() == content
    second = service.ingest_csv(source, "retry_db")
    assert second.batch_id == first.batch_id and second.status == "SUCCEEDED"
    assert raw.read_bytes() == content
    with factory() as session:
        batch = session.get(IngestionBatch, second.batch_id)
        assert batch.attempt_count == 2 and len(batch.attempt_history) == 1


def test_permanent_parse_failure_is_not_reprocessed_on_repeat(ingestion, monkeypatch):
    service, factory, tmp_path = ingestion
    source = tmp_path / "bad.json"
    source.write_text("{broken}", encoding="utf-8")
    calls = 0
    inspect = __import__("sentinel.ingestion.service", fromlist=["inspect_json"]).inspect_json

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return inspect(*args, **kwargs)

    monkeypatch.setattr("sentinel.ingestion.service.inspect_json", counted)
    first = service.ingest_json(source, "permanent")
    second = service.ingest_json(source, "permanent")
    assert first.status == second.status == "FAILED_PERMANENT"
    assert first.batch_id == second.batch_id and calls == 1
    with factory() as session:
        batch = session.get(IngestionBatch, first.batch_id)
        assert batch.attempt_count == 1 and batch.attempt_history


def test_concurrent_identical_ingestion_returns_one_canonical_batch(ingestion, monkeypatch):
    service, factory, tmp_path = ingestion
    source = tmp_path / "concurrent.csv"
    source.write_bytes(b"id\n1\n2\n")
    barrier = Barrier(2)
    original = __import__("sentinel.ingestion.service", fromlist=["make_idempotency_key"]).make_idempotency_key

    def synchronized(*args):
        barrier.wait(timeout=10)
        return original(*args)

    monkeypatch.setattr("sentinel.ingestion.service.make_idempotency_key", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: service.ingest_csv(source, "concurrent"), range(2)))
    assert results[0].batch_id == results[1].batch_id
    assert {result.status for result in results} == {"SUCCEEDED"}
    with factory() as session:
        assert len(session.scalars(select(IngestionBatch)).all()) == 1


def test_concurrent_dataset_registration_for_different_batches(ingestion, monkeypatch):
    service, factory, tmp_path = ingestion
    paths = []
    for i in range(2):
        source = tmp_path / f"parallel-{i}.csv"
        source.write_text(f"id\n{i}\n", encoding="utf-8")
        paths.append(source)
    barrier = Barrier(2)
    thread_state = local()
    original = __import__("sentinel.ingestion.repository", fromlist=["ensure_dataset"]).ensure_dataset

    def synchronized(session, name):
        if not getattr(thread_state, "passed_barrier", False):
            thread_state.passed_barrier = True
            barrier.wait(timeout=10)
        return original(session, name)

    monkeypatch.setattr("sentinel.ingestion.service.ensure_dataset", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda path: service.ingest_csv(path, "parallel_dataset"), paths))
    assert all(result.status == "SUCCEEDED" for result in results)
    with factory() as session:
        batches = session.scalars(select(IngestionBatch)).all()
        assert len(batches) == 2
        assert len({batch.dataset_id for batch in batches}) == 1


def test_missing_and_unsupported_preflight_failures_are_persisted(ingestion):
    service, session_factory, tmp_path = ingestion
    missing = service.ingest_csv(tmp_path / "missing.csv", "preflight")
    unsupported_path = tmp_path / "unsupported.txt"
    unsupported_path.write_text("content", encoding="utf-8")
    unsupported = service.ingest_csv(unsupported_path, "preflight")
    assert service.ingest_csv(tmp_path / "missing.csv", "preflight").batch_id == missing.batch_id
    assert service.ingest_csv(unsupported_path, "preflight").batch_id == unsupported.batch_id
    unreadable_path = tmp_path / "unreadable.csv"
    unreadable_path.mkdir()
    unreadable = service.ingest_csv(unreadable_path, "preflight")
    assert unreadable.status == "FAILED_RETRYABLE"
    assert "unreadable" in unreadable.error.lower()
    assert missing.status == "FAILED_RETRYABLE"
    assert unsupported.status == "FAILED_PERMANENT"
    with session_factory() as session:
        recorded = [session.get(IngestionBatch, result.batch_id) for result in (missing, unsupported)]
        assert all(batch is not None and batch.sha256 is None for batch in recorded)


def test_database_failure_is_reported_without_raw_write(tmp_path):
    class BrokenFactory:
        def begin(self):
            raise OperationalError("connect", {}, RuntimeError("database unavailable"))

        def __call__(self):
            raise OperationalError("connect", {}, RuntimeError("database unavailable"))

    service = IngestionService(BrokenFactory(), tmp_path / "data")
    source = tmp_path / "data.csv"
    source.write_text("id\n1\n", encoding="utf-8")
    with pytest.raises(IngestionPersistenceError, match="database unavailable"):
        service.ingest_csv(source, "dataset")
    assert list((tmp_path / "data" / "raw").rglob("original.csv")) == []
