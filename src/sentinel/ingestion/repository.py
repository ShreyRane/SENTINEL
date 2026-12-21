"""SQLAlchemy persistence helpers for ingestion metadata."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sentinel.database.models import DataSource, Dataset, IngestionBatch


LOCAL_SOURCE_NAME = "local-files"


def ensure_dataset(session: Session, name: str) -> tuple[DataSource, Dataset]:
    source = session.scalar(select(DataSource).where(DataSource.name == LOCAL_SOURCE_NAME))
    if source is None:
        try:
            with session.begin_nested():
                source = DataSource(name=LOCAL_SOURCE_NAME, source_type="local_file")
                session.add(source)
                session.flush()
        except IntegrityError:
            source = session.scalar(select(DataSource).where(DataSource.name == LOCAL_SOURCE_NAME))
            if source is None:
                raise
    dataset = session.scalar(
        select(Dataset).where(Dataset.source_id == source.id, Dataset.name == name)
    )
    if dataset is None:
        try:
            with session.begin_nested():
                dataset = Dataset(source_id=source.id, name=name)
                session.add(dataset)
                session.flush()
        except IntegrityError:
            dataset = session.scalar(
                select(Dataset).where(Dataset.source_id == source.id, Dataset.name == name)
            )
            if dataset is None:
                raise
    return source, dataset


def find_by_idempotency_key(session: Session, key: str) -> IngestionBatch | None:
    return session.scalar(select(IngestionBatch).where(IngestionBatch.idempotency_key == key))

