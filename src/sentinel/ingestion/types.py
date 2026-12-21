"""Public ingestion result type."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IngestionResult:
    batch_id: str
    dataset_name: str
    file_format: str
    record_count: int
    checksum: str | None
    raw_uri: str | None
    status: str
    reused: bool = False
    error: str | None = None
