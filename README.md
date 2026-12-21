# SENTINEL

SENTINEL is a local-first data reliability platform. The Phase 0/1 foundation and Phase 2 local CSV/JSON ingestion path are implemented. Validation, anomaly detection, recovery, orchestration, and the dashboard remain future phases.

## Current implementation

- Python package and environment-backed settings
- Structured JSON logging
- SQLAlchemy database engine and initial relational schema
- Alembic migration workflow
- SQLite as the low-resource development default; PostgreSQL remains the full-demo database target
- CLI commands for migration, connectivity check, and idempotent sample catalog registration
- Bounded deterministic sample CSV generation under data/samples
- CSV ingestion using bounded Pandas chunks, plus JSON object/array and JSONL ingestion
- Append-only raw batch storage with source-byte preservation, SHA-256 checksums, and create-only promotion
- SQLAlchemy batch metadata, retry leases, attempt history, and content-based idempotency
- Retryable storage/database failures and permanent parse failures with explicit lifecycle states

See PROJECT_STATUS.md for verified status and REQUIREMENTS_TRACKER.md for requirement coverage.

## Prerequisites

Python 3.11–3.13 and Git. The lightweight foundation uses SQLite and does not require Docker or PostgreSQL.

## Setup on Windows PowerShell

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

If Python 3.13 is not installed, use an installed 3.11 or 3.12 interpreter.

## Run the foundation

    sentinel init
    sentinel health
    sentinel sample
    sentinel sample-data --rows 24
    sentinel ingest csv data/samples/sample_observations.csv --dataset observations
    sentinel ingest json path\to\events.jsonl --dataset events
    python -m pytest

The default SQLite file is data/sentinel.db. Set SENTINEL_DATABASE_URL to a SQLite URL to use another local database. Relative SQLite paths resolve from the repository root. Set SENTINEL_DATA_ROOT to choose a different raw-data root. Ingestion applies Alembic migrations, stores original bytes below `data/raw/<format>/<dataset>/<batch-id>/`, and persists metadata. Identical content, dataset, and input format requests share one idempotency key and batch; `.jsonl`/`.ndjson` are distinct input formats from `.json`. CSV parsing is chunked (default 50,000 rows); use `--chunksize` to tune it. JSON arrays and JSONL are streamed record by record. A top-level JSON object and individual array/JSONL records are limited to 16 MiB by default; change this with JSON `--max-record-bytes`. Oversized records fail with an actionable message and are not truncated.

Batch states are `PENDING` (registered), `PROCESSING` (held by a database lease), `STORED` (raw copy verified), `SUCCEEDED`, `FAILED_RETRYABLE`, and `FAILED_PERMANENT`. Processing claims expire after one hour if a worker stops; retries verify/reuse an existing raw file or safely restage it. Up to five processing attempts are allowed by default. Parse failures are permanent for the same content checksum; changing the input bytes creates a new idempotency identity. Preflight failures without readable content have no content checksum and use a path-scoped idempotency key; when the file later becomes readable, its content checksum starts a normal content-based batch.

## PostgreSQL

PostgreSQL is not required for this phase. Install the optional driver with python -m pip install -e ".[postgres]", then set SENTINEL_DATABASE_URL to a postgresql+psycopg2 URL. Do not place real credentials in committed files. PostgreSQL server setup and connection verification remain pending.

## Architecture and database

See docs/architecture.md and docs/database-design.md. The initial migration contains source and dataset registration, ingestion-batch metadata, and audit-event tables. Later phase entities will be introduced with additive migrations.

## Current phase boundary

REST API and PostgreSQL-source ingestion, validation, quality scoring, anomaly detection, pipeline execution, recovery, UI, authentication, and operational monitoring are not implemented. SQLite and PostgreSQL schemas use the same migration chain, but a PostgreSQL server has not been connected in this phase. Concurrent identical requests coordinate through database uniqueness and batch leases. A worker that runs longer than its lease can be reclaimed after one hour; the stale worker is prevented from committing batch state with its old lease token, though it may finish redundant read-only parsing.
