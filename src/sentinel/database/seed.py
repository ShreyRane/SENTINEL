"""Idempotent seed of a demo source and dataset registration."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from sentinel.database.models import DataSource, Dataset


def seed_demo_catalog(session: Session) -> tuple[DataSource, Dataset]:
    source = session.scalar(select(DataSource).where(DataSource.name == "local-demo"))
    if source is None:
        source = DataSource(name="local-demo", source_type="local", description="Local fixture catalog.")
        session.add(source)
        session.flush()
    dataset = session.scalar(select(Dataset).where(Dataset.source_id == source.id, Dataset.name == "sample-observations"))
    if dataset is None:
        dataset = Dataset(source_id=source.id, name="sample-observations", description="Sample fixture; ingestion is a later phase.")
        session.add(dataset)
        session.flush()
    return source, dataset
