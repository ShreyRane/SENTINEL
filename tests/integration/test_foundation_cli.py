from sqlalchemy import inspect, select

from sentinel.cli import main
from sentinel.common.config import Settings
from sentinel.database.engine import make_engine, make_session_factory
from sentinel.database.models import AuditEvent, DataSource, Dataset, IngestionBatch


def test_migrations_health_and_sample_are_real_and_idempotent(tmp_path, capsys):
    database = tmp_path / "sentinel-test.db"
    url = f"sqlite:///{database.as_posix()}"

    assert main(["--database-url", url, "init"]) == 0
    assert main(["--database-url", url, "health"]) == 0
    assert main(["--database-url", url, "sample"]) == 0
    assert main(["--database-url", url, "sample"]) == 0

    engine = make_engine(Settings.from_env(database_url=url))
    names = set(inspect(engine).get_table_names())
    assert {"alembic_version", "data_sources", "datasets", "ingestion_batches", "audit_events"} <= names
    factory = make_session_factory(engine)
    with factory() as session:
        assert len(session.scalars(select(DataSource)).all()) == 1
        assert len(session.scalars(select(Dataset)).all()) == 1
        assert session.scalars(select(IngestionBatch)).all() == []
        assert session.scalars(select(AuditEvent)).all() == []
    engine.dispose()
    assert "health: ok" in capsys.readouterr().out
