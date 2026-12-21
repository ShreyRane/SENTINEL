# SENTINEL Architecture

## Current phase boundary

Phase 0 and Phase 1 establish configuration, logging, relational persistence, migrations, and the command-line interface. Phase 2 adds local CSV and JSON/JSONL ingestion. Validation, anomaly detection, diagnosis, recovery, and orchestration remain deferred.

## Runtime layers

- Presentation: current CLI; Streamlit is planned in a later dashboard phase.
- Application: CLI handlers call shared ingestion services; they contain no reader or storage logic.
- Persistence: SQLAlchemy models and session factory; Alembic owns schema evolution. `ingestion_batches` links a local source and dataset to batch metadata.
- Storage: SQLite by default; PostgreSQL URL support remains available. Raw input is kept separate from processed data.
- Data: tracked sample fixture; runtime raw data is ignored by Git.

## Ingestion lifecycle

The service computes the source SHA-256 and an idempotency key from format, dataset name, and checksum. JSON Lines suffixes (`.jsonl` and `.ndjson`) are included as format variants so identical bytes with incompatible parsing modes do not alias. It reserves a `PENDING` batch, then atomically claims it by updating the row to `PROCESSING` with a random lease token and expiry. A database unique index on the idempotency key prevents duplicate batches; source and dataset registration use nested transactions to resolve uniqueness races. Requests that find an active lease wait for the canonical batch rather than processing it concurrently.

The lease owner copies bytes in bounded blocks to a temporary file in the destination batch directory, fsyncs and verifies the copy, then uses an atomic create-only hard link to publish `original.<extension>`. Metadata advances to `STORED`; the reader validates and inspects the stored copy; a final token-conditional transaction records schema, record count, detected JSON format, completion time, and `SUCCEEDED`. Lease expiry is one hour. A restarted worker can reclaim an expired `PROCESSING` batch. The old worker cannot commit state after its token is replaced. For very long processing that exceeds the lease, two workers could perform redundant reads, but only the current lease owner can commit.

The lifecycle is `PENDING` → `PROCESSING` → `STORED` → `SUCCEEDED`. Storage or database failures become `FAILED_RETRYABLE`; parse and raw-integrity failures become `FAILED_PERMANENT`. Up to five claims are allowed by default. Retryable batches can be reclaimed while under that limit. Permanent parse failures for identical bytes return the existing failure; changed bytes produce a new key. Attempt count and timestamped error history remain in metadata after successful retry. Preflight failures without a readable file have no content checksum and use a path-scoped idempotency key; when the input becomes readable, normal content-based identity is used. Unsupported-extension attempts use a stable path/extension identity. If database access is unavailable, no misleading batch row is claimed as persisted.

Storage layout:

    data/raw/csv/<dataset>/<batch-id>/original.csv
    data/raw/json/<dataset>/<batch-id>/original.json   # or .jsonl/.ndjson

Dataset names are restricted to safe filename characters, symlink components are rejected, resolved paths are checked under the raw root, and an existing batch destination is never overwritten. If a matching raw file already exists, its checksum must match before reuse; a missing file is restaged. Stale `.incoming-*` files are removed only while a worker owns the batch lease and only when no final raw file exists. Unexpected batch-directory contents stop processing rather than being deleted.

CSV is parsed in configurable Pandas chunks. JSON arrays are decoded one item at a time with Python's standard `JSONDecoder`; JSONL is read one bounded line at a time. The union of object keys across all records is captured in first-seen order, and item types are recorded so inconsistent structures remain visible. A top-level JSON object is a single record and each individual array/JSONL record has a configurable 16 MiB default limit (`--max-record-bytes`); oversized values fail without truncation. The union schema is bounded to 100,000 distinct keys.

Airflow DAGs, if added, will invoke shared application services. They will not contain duplicate pipeline business logic.

## Lightweight development

The default install uses Python and a local SQLite file. Airflow, PostgreSQL, Spark, Prometheus, and Grafana are not started by default. Optional dependencies and service profiles will be introduced in the phases where their functionality is implemented.

## CLI workflow

    sentinel init
    sentinel health
    sentinel sample
    sentinel ingest csv data/samples/sample_observations.csv --dataset observations
    sentinel ingest json data/events.jsonl --dataset events
    sentinel ingest json data/large-array.json --dataset events --max-record-bytes 33554432

`init` applies the Alembic migrations, `health` performs a database connectivity query, `sample` idempotently registers one local source and dataset, and `ingest` invokes the shared ingestion service after applying migrations.

## Future flow

Sources -> ingestion batches -> immutable raw storage -> validation and quarantine -> anomaly events -> deterministic diagnosis and recovery -> persisted observability -> dashboard.

Raw storage and local file ingestion are implemented. API/database source ingestion, validation, and later business workflows are not implemented in Phase 2. SQLite coordinates claims through conditional updates; PostgreSQL uses the same row-level update and uniqueness constraints. Busy SQLite writers can still receive a database-lock error, which is recorded as retryable when a batch lease exists.
