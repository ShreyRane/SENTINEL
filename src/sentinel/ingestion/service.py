"""Application services for immutable CSV and JSON ingestion."""

from __future__ import annotations

import logging
import hashlib
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from uuid import uuid4

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from sentinel.database.models import IngestionBatch
from sentinel.ingestion.batch_ids import make_idempotency_key, new_batch_id
from sentinel.ingestion.checksum import sha256_file
from sentinel.ingestion.csv_reader import inspect_csv
from sentinel.ingestion.errors import (
    IngestionError,
    IngestionPersistenceError,
    InvalidDatasetName,
    RawIntegrityError,
    RawStorageError,
    UnsupportedFileError,
)
from sentinel.ingestion.json_reader import inspect_json
from sentinel.ingestion.raw_storage import RawStorage
from sentinel.ingestion.repository import ensure_dataset, find_by_idempotency_key
from sentinel.ingestion.types import IngestionResult

logger = logging.getLogger("sentinel.ingestion")
_ACTIVE_STATES = {"PENDING", "STORED", "FAILED_RETRYABLE", "PROCESSING"}
_TERMINAL_STATES = {"SUCCEEDED", "FAILED_PERMANENT"}
_LEASE_LENGTH = timedelta(hours=1)
_WAIT_SECONDS = 30.0


class IngestionService:
    """Coordinate retries with database leases and immutable file promotion."""

    def __init__(
        self,
        session_factory: Callable[[], Session],
        data_root: Path,
        *,
        max_attempts: int = 5,
        json_max_record_bytes: int = 16 * 1024 * 1024,
    ) -> None:
        if max_attempts < 1 or json_max_record_bytes < 1:
            raise ValueError("max_attempts and json_max_record_bytes must be positive")
        self.session_factory = session_factory
        self.storage = RawStorage(data_root)
        self.data_root = data_root.resolve()
        self.max_attempts = max_attempts
        self.json_max_record_bytes = json_max_record_bytes

    def ingest_csv(
        self, file_path: Path | str, dataset_name: str, *, encoding: str = "utf-8", chunksize: int = 50_000
    ) -> IngestionResult:
        return self._ingest(file_path, dataset_name, "csv", encoding=encoding, chunksize=chunksize)

    def ingest_json(self, file_path: Path | str, dataset_name: str) -> IngestionResult:
        return self._ingest(file_path, dataset_name, "json")

    @staticmethod
    def _utcnow() -> datetime:
        # SQLite stores timezone-aware datetimes without offsets; use naive UTC
        # consistently for comparable lease timestamps across supported dialects.
        return datetime.now(timezone.utc).replace(tzinfo=None)

    def _ingest(
        self,
        file_path: Path | str,
        dataset_name: str,
        file_format: str,
        *,
        encoding: str = "utf-8",
        chunksize: int = 50_000,
    ) -> IngestionResult:
        path = Path(file_path).expanduser()
        expected = {"csv": {".csv"}, "json": {".json", ".jsonl", ".ndjson"}}[file_format]
        try:
            self.storage.validate_dataset(dataset_name)
        except InvalidDatasetName:
            raise
        if chunksize < 1:
            raise IngestionError("CSV chunksize must be a positive integer")
        if path.suffix.lower() not in expected:
            error = UnsupportedFileError(
                f"Expected {file_format.upper()} file with extension {', '.join(sorted(expected))}"
            )
            preflight_digest = hashlib.sha256(
                f"unsupported\0{file_format}\0{dataset_name}\0{path.absolute()}\0{path.suffix.lower()}".encode()
            ).hexdigest()
            key = make_idempotency_key(file_format, dataset_name, preflight_digest, "preflight")
            return self._record_preflight_failure(
                path, dataset_name, file_format, error, retryable=False, idempotency_key=key
            )

        try:
            checksum, size = sha256_file(path)
        except OSError as exc:
            error = IngestionError(f"Input file is missing or unreadable: {exc}")
            preflight_digest = hashlib.sha256(
                f"unreadable\0{file_format}\0{dataset_name}\0{path.absolute()}".encode()
            ).hexdigest()
            key = make_idempotency_key(file_format, dataset_name, preflight_digest, "preflight")
            return self._record_preflight_failure(
                path, dataset_name, file_format, error, retryable=True, idempotency_key=key
            )

        variant = path.suffix.lower() if file_format == "json" and path.suffix.lower() != ".json" else None
        key = make_idempotency_key(file_format, dataset_name, checksum, variant)
        batch_id = self._reserve_batch(path, dataset_name, file_format, checksum, size, key)
        lease_token = self._claim_or_wait(batch_id, key, dataset_name)
        if lease_token is None:
            with self.session_factory() as session:
                canonical = session.get(IngestionBatch, batch_id)
                if canonical is None:
                    raise IngestionPersistenceError("Canonical ingestion batch disappeared")
                return self._result(canonical, dataset_name, reused=True)

        raw_uri: str | None = None
        try:
            raw_uri = self.storage.store(path, file_format, dataset_name, batch_id, checksum)
            self._set_stored(batch_id, lease_token, raw_uri)
            raw_path = self.data_root / Path(raw_uri)
            if not raw_path.is_file() or sha256_file(raw_path)[0] != checksum:
                raise RawStorageError("Stored raw file is missing or its checksum does not match")
            if file_format == "csv":
                count, schema = inspect_csv(raw_path, encoding, chunksize)
                detected_json_format = None
            else:
                count, detected_json_format, schema = inspect_json(
                    raw_path,
                    path.suffix.lower() != ".json",
                    max_record_bytes=self.json_max_record_bytes,
                )
            self._complete(batch_id, lease_token, count, schema, detected_json_format)
        except RawIntegrityError as exc:
            self._record_failure(batch_id, lease_token, str(exc), retryable=False, raw_uri=raw_uri)
        except RawStorageError as exc:
            self._record_failure(batch_id, lease_token, str(exc), retryable=True, raw_uri=raw_uri)
        except IngestionPersistenceError as exc:
            self._record_failure(batch_id, lease_token, str(exc), retryable=True, raw_uri=raw_uri)
        except IngestionError as exc:
            self._record_failure(batch_id, lease_token, str(exc), retryable=False, raw_uri=raw_uri)
        except (SQLAlchemyError, OSError) as exc:
            logger.exception("Transient ingestion persistence or storage failure for batch %s", batch_id)
            self._record_failure(batch_id, lease_token, str(exc), retryable=True, raw_uri=raw_uri)

        with self.session_factory() as session:
            canonical = session.get(IngestionBatch, batch_id)
            if canonical is None:
                raise IngestionPersistenceError("Ingestion metadata disappeared after processing")
            return self._result(canonical, dataset_name, reused=canonical.status != "SUCCEEDED")

    def _record_preflight_failure(
        self,
        path: Path,
        dataset_name: str,
        file_format: str,
        error: IngestionError,
        *,
        retryable: bool,
        idempotency_key: str,
    ) -> IngestionResult:
        now = self._utcnow()
        batch = IngestionBatch(
            id=new_batch_id(),
            status="FAILED_RETRYABLE" if retryable else "FAILED_PERMANENT",
            original_file_name=path.name[:255],
            file_format=file_format,
            started_at=now,
            completed_at=now,
            attempt_count=1,
            idempotency_key=idempotency_key,
            error_summary=str(error)[:4000],
            attempt_history=[{"at": now.isoformat(), "status": "failed", "error": str(error)[:1000]}],
        )
        for attempt in range(5):
            try:
                with self.session_factory.begin() as session:
                    existing = find_by_idempotency_key(session, idempotency_key)
                    if existing is not None:
                        return self._result(existing, dataset_name, reused=True)
                    source, dataset = ensure_dataset(session, dataset_name)
                    batch.source_id = source.id
                    batch.dataset_id = dataset.id
                    session.add(batch)
                    session.flush()
                return self._result(batch, dataset_name, reused=False)
            except IntegrityError:
                # The failed transaction is rolled back before reloading.
                with self.session_factory() as session:
                    existing = find_by_idempotency_key(session, idempotency_key)
                    if existing is not None:
                        return self._result(existing, dataset_name, reused=True)
                if attempt == 4:
                    raise IngestionPersistenceError("Concurrent preflight registration did not settle")
            except OperationalError as exc:
                if "locked" not in str(exc).lower() or attempt == 4:
                    raise IngestionPersistenceError(
                        f"Could not record preflight ingestion failure: {exc}"
                    ) from exc
            except SQLAlchemyError as exc:
                raise IngestionPersistenceError(f"Could not record preflight ingestion failure: {exc}") from exc
            time.sleep(0.02 * (attempt + 1))
        raise IngestionPersistenceError("Could not persist preflight ingestion failure")

    def _reserve_batch(
        self, path: Path, dataset_name: str, file_format: str, checksum: str, size: int, key: str
    ) -> str:
        for attempt in range(5):
            try:
                with self.session_factory.begin() as session:
                    existing = find_by_idempotency_key(session, key)
                    if existing is not None:
                        return existing.id
                    source, dataset = ensure_dataset(session, dataset_name)
                    batch_id = new_batch_id()
                    session.add(
                        IngestionBatch(
                            id=batch_id,
                            source_id=source.id,
                            dataset_id=dataset.id,
                            status="PENDING",
                            original_file_name=path.name[:255],
                            file_format=file_format,
                            file_size_bytes=size,
                            sha256=checksum,
                            idempotency_key=key,
                            started_at=self._utcnow(),
                            attempt_history=[],
                        )
                    )
                    session.flush()
                    return batch_id
            except IntegrityError:
                # The failed transaction is rolled back by the context manager
                # before the canonical row is loaded in a fresh transaction.
                with self.session_factory() as session:
                    canonical = find_by_idempotency_key(session, key)
                    if canonical is not None:
                        return canonical.id
                if attempt == 4:
                    raise IngestionPersistenceError("Concurrent batch registration did not settle")
                time.sleep(0.02 * (attempt + 1))
            except OperationalError as exc:
                if "locked" not in str(exc).lower() or attempt == 4:
                    raise IngestionPersistenceError(f"Database registration failed: {exc}") from exc
                time.sleep(0.02 * (attempt + 1))
            except SQLAlchemyError as exc:
                raise IngestionPersistenceError(f"Database registration failed: {exc}") from exc
        raise IngestionPersistenceError("Could not reserve an ingestion batch")

    def _claim_or_wait(self, batch_id: str, key: str, dataset_name: str) -> str | None:
        deadline = time.monotonic() + _WAIT_SECONDS
        while True:
            token = str(uuid4())
            now = self._utcnow()
            try:
                with self.session_factory.begin() as session:
                    result = session.execute(
                        update(IngestionBatch)
                        .where(
                            IngestionBatch.id == batch_id,
                            IngestionBatch.attempt_count < self.max_attempts,
                            IngestionBatch.status.in_(tuple(_ACTIVE_STATES)),
                            or_(
                                IngestionBatch.lease_expires_at.is_(None),
                                IngestionBatch.lease_expires_at <= now,
                            ),
                        )
                        .values(
                            status="PROCESSING",
                            lease_token=token,
                            lease_expires_at=now + _LEASE_LENGTH,
                            attempt_count=IngestionBatch.attempt_count + 1,
                            error_summary=None,
                        )
                    )
                    claimed = result.rowcount == 1
                if claimed:
                    return token
            except SQLAlchemyError as exc:
                raise IngestionPersistenceError(f"Could not claim ingestion batch: {exc}") from exc

            with self.session_factory() as session:
                batch = find_by_idempotency_key(session, key)
                if batch is None:
                    raise IngestionPersistenceError("Canonical ingestion batch disappeared")
                if batch.status in _TERMINAL_STATES:
                    return None
                if batch.attempt_count >= self.max_attempts:
                    expired = (
                        batch.status == "FAILED_RETRYABLE"
                        or (
                            batch.status == "PROCESSING"
                            and batch.lease_expires_at is not None
                            and batch.lease_expires_at <= self._utcnow()
                        )
                    )
                    if expired:
                        reason = "Maximum ingestion attempts exhausted; operator action is required"
                        with self.session_factory.begin() as update_session:
                            update_session.execute(
                                update(IngestionBatch)
                                .where(
                                    IngestionBatch.id == batch.id,
                                    IngestionBatch.attempt_count >= self.max_attempts,
                                    IngestionBatch.status.in_(("FAILED_RETRYABLE", "PROCESSING")),
                                )
                                .values(status="FAILED_PERMANENT", error_summary=reason)
                            )
                        return None
                if batch.status != "PROCESSING":
                    continue
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.05)

    def _set_stored(self, batch_id: str, token: str, raw_uri: str) -> None:
        with self.session_factory.begin() as session:
            result = session.execute(
                update(IngestionBatch)
                .where(IngestionBatch.id == batch_id, IngestionBatch.lease_token == token)
                .values(status="STORED", raw_uri=raw_uri, lease_expires_at=self._utcnow() + _LEASE_LENGTH)
            )
            if result.rowcount != 1:
                raise IngestionPersistenceError("Ingestion lease was lost before raw storage was recorded")

    def _complete(
        self,
        batch_id: str,
        token: str,
        count: int,
        schema: dict[str, object],
        detected_json_format: str | None,
    ) -> None:
        with self.session_factory.begin() as session:
            result = session.execute(
                update(IngestionBatch)
                .where(IngestionBatch.id == batch_id, IngestionBatch.lease_token == token)
                .values(
                    status="SUCCEEDED",
                    rows_received=count,
                    schema_metadata=schema,
                    detected_json_format=detected_json_format,
                    completed_at=self._utcnow(),
                    error_summary=None,
                    lease_token=None,
                    lease_expires_at=None,
                )
            )
            if result.rowcount != 1:
                raise IngestionPersistenceError("Ingestion lease was lost before completion")

    def _record_failure(
        self, batch_id: str, token: str, reason: str, *, retryable: bool, raw_uri: str | None
    ) -> None:
        now = self._utcnow()
        status = "FAILED_RETRYABLE" if retryable else "FAILED_PERMANENT"
        try:
            with self.session_factory.begin() as session:
                batch = session.get(IngestionBatch, batch_id)
                if batch is None or batch.lease_token != token:
                    return
                history = list(batch.attempt_history or [])
                history.append({"at": now.isoformat(), "status": status, "error": reason[:1000]})
                batch.attempt_history = history
                batch.status = status
                batch.error_summary = reason[:4000]
                batch.raw_uri = raw_uri or batch.raw_uri
                batch.completed_at = now
                batch.lease_token = None
                batch.lease_expires_at = None
        except SQLAlchemyError as exc:
            logger.exception("Could not persist failure status for batch %s", batch_id)
            raise IngestionPersistenceError(f"Could not record ingestion failure: {exc}") from exc

    def _result(self, batch: IngestionBatch, dataset_name: str, reused: bool) -> IngestionResult:
        return IngestionResult(
            batch_id=batch.id,
            dataset_name=dataset_name,
            file_format=batch.file_format or "unknown",
            record_count=batch.rows_received,
            checksum=batch.sha256,
            raw_uri=batch.raw_uri,
            status=batch.status,
            reused=reused,
            error=batch.error_summary or (None if batch.status == "SUCCEEDED" else f"Batch status: {batch.status}"),
        )
