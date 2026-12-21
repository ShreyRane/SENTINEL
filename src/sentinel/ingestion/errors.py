"""Errors raised by the ingestion subsystem."""


class IngestionError(Exception):
    """Base error for invalid or unsuccessful ingestion operations."""


class UnsupportedFileError(IngestionError):
    """The input filename does not match the requested ingestion format."""


class InvalidDatasetName(IngestionError):
    """The dataset name cannot be used as a storage directory name."""


class RawStorageError(IngestionError):
    """A storage operation failed and may be retried safely."""


class RawIntegrityError(IngestionError):
    """A pre-existing raw batch conflicts with the expected source bytes."""


class IngestionPersistenceError(IngestionError):
    """Batch metadata could not be persisted."""
