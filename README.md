# SENTINEL

SENTINEL is a local-first data reliability platform. This repository is at the project foundation and core database setup stage. It does not yet implement ingestion, validation, anomaly detection, recovery, orchestration, or a dashboard.

## Current implementation

- Python package and environment-backed settings
- Structured JSON logging
- SQLAlchemy database engine and initial relational schema
- Alembic migration workflow
- SQLite as the low-resource development default; PostgreSQL remains the full-demo database target
- CLI commands for migration, connectivity check, and idempotent sample catalog registration
- Bounded deterministic sample CSV generation under data/samples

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
    python -m pytest

The default SQLite file is data/sentinel.db. Set SENTINEL_DATABASE_URL to a SQLite URL to use another local database. Relative SQLite paths resolve from the repository root. Sample generation writes only within data/samples, refuses to overwrite an existing file, and accepts between 1 and 100,000 rows.

## PostgreSQL

PostgreSQL is not required for this phase. Install the optional driver with python -m pip install -e ".[postgres]", then set SENTINEL_DATABASE_URL to a postgresql+psycopg2 URL. Do not place real credentials in committed files. PostgreSQL server setup and connection verification remain pending.

## Architecture and database

See docs/architecture.md and docs/database-design.md. The initial migration contains source and dataset registration, ingestion-batch metadata, and audit-event tables. Later phase entities will be introduced with additive migrations.

## Limitations

This phase establishes a runnable foundation only. The sample command registers source/dataset catalog metadata; sample-data generates a CSV fixture but does not ingest it. Database health checks connectivity only. No UI, API service, production authentication, or operational monitoring is implemented yet.
