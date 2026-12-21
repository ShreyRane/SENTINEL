# SENTINEL — Project Status

**Project:** SENTINEL — Self-Healing Data Platform with Automated Data Quality, Anomaly Detection and Data Observability  
**Status document version:** 3.0
**Last updated:** 2026-12-20
**Current phase:** Phase 2 — Local File Ingestion
**Overall status:** In Progress  
**Project workspace:** D:\Projects\SENTINEL

## 1. Executive Summary

SENTINEL is being built incrementally as a local-first data reliability platform. The default runtime is designed for an 8 GB Windows laptop and uses SQLite for lightweight development; PostgreSQL remains the full-demo database target.

**Current summary:** Phase 0/1 foundation remains intact. Local CSV, JSON object/array and JSONL ingestion now use database-backed processing leases, safe retries, permanent parse-failure states, append-only raw copies, and SHA-256 verification. Array and JSONL schema capture unions keys across records. REST and PostgreSQL-source connectors remain outstanding, so Phase 2 is still in progress.

## 2. Phase Status

| Phase | Scope | Status | Evidence / Notes |
|---|---|---|---|
| Phase 0 | Repository, docs, configuration, logging, package layout, test setup | Complete | 18 tests and Ruff check passed on Windows Python 3.13.5 |
| Phase 1 | Database abstraction, migrations, health check, sample data, minimal app | Complete | Alembic SQLite migration, health command, idempotent catalog seed, bounded sample CSV generation, and integration tests passed |
| Phase 2 | CSV/JSON/API/PostgreSQL ingestion and raw preservation | In Progress | Local file ingestion includes retry leases and streamed JSON arrays; REST and PostgreSQL-source ingestion remain planned |
| Phase 3 | Quality rules, schema validation, scoring | Not Started | |
| Phase 4 | Anomaly detection | Not Started | |
| Phase 5 | Pipeline/task tracking and diagnosis | Not Started | |
| Phase 6 | Recovery, quarantine, reprocessing, backfill | Not Started | |
| Phase 7 | Failure Simulation Lab | Not Started | |
| Phase 8 | Streamlit dashboard | Not Started | |
| Phase 9 | dbt and optional Airflow | Not Started | |
| Phase 10 | Optional Spark and Prometheus/Grafana | Not Started | |
| Phase 11 | Hardening, tests, docs, portfolio demo | Not Started | |

## 3. Current Implementation

### 3.1 Implemented and verified

- Python package metadata and pinned lightweight dependencies.
- Environment-backed settings and JSON structured logging.
- SQLAlchemy engine/session setup and initial source/dataset/batch/audit models.
- Alembic baseline migration.
- CLI commands: init, health, sample catalog registration.
- Checked-in deterministic sample CSV fixture and bounded sample generator command.
- CSV ingestion with chunked Pandas reads and configurable encoding.
- JSON object/array and line-streamed JSONL inspection; malformed input is retained and marked failed after raw storage.
- UUID batch IDs, SHA-256, format/size/name/schema metadata, completion status, and dataset/source foreign keys.
- Create-only append-only raw file storage with safe dataset path validation, checksum verification, and content/format/dataset idempotency.
- Explicit PENDING/PROCESSING/STORED/SUCCEEDED/FAILED_RETRYABLE/FAILED_PERMANENT lifecycle with one-hour database leases and five-attempt limit.
- Concurrent batch reservation and source/dataset creation handling using unique constraints, savepoints, and conditional database updates.
- Retry attempt history, interrupted staging cleanup, safe missing-raw restaging, and preflight failure records where identity is available.
- Incremental JSON array and JSONL parsing, a 16 MiB configurable per-record limit, and union-of-keys schema metadata.
- Additive Alembic migrations 0002 and 0003 and CLI `ingest csv` / `ingest json` commands.
- Architecture, database, and demo documentation updated for Phase 2.
- Requirements tracker and lightweight CI workflow.

### 3.2 Not implemented

REST API and PostgreSQL-source ingestion; validation and quality scoring; schema evolution workflows; anomaly detection; pipeline execution tracking; diagnosis; recovery; quarantine/reprocessing; dashboard; Airflow; dbt; Spark; Prometheus/Grafana; Docker profiles; scale benchmarks.

### 3.3 Blockers

| Blocker | Impact | Resolution / Owner | Status |
|---|---|---|---|
| No local PostgreSQL service was used | PostgreSQL runtime remains unverified | Verify in a later infrastructure phase | Open |

## 4. Environment and Runtime Verification

| Component | Status | Evidence |
|---|---|---|
| Windows | Verified | CLI and tests executed on Windows |
| Python | Verified | Project virtual environment uses Python 3.13.5 |
| Git | Verified | 2.49.0.windows.1; 91b5d3c is on main and origin/main; branch synchronized |
| SQLite | Verified | Alembic revisions 0001–0003 applied and checked; health, seed, ingestion, retries and concurrent SQLite tests passed |
| PostgreSQL | Partially verified | psycopg2 driver installed; SQLAlchemy engine construction passed; server connection not tested |
| Docker/Compose | Not verified | Not started |
| Airflow/dbt/Spark/Prometheus/Grafana | Not verified | Deferred optional phases |

## 5. Test and Quality Summary

| Category | Latest result | Command / evidence | Notes |
|---|---|---|---|
| Unit and integration tests | Passed | Full pytest suite: 52 passed | Includes retries, SQLite concurrency, preflight failure records, pending/expired staging recovery, streaming JSON and schema union |
| Migration checks | Passed | Fresh SQLite upgrade through 0003; Alembic check found no model drift | |
| Lightweight startup | Passed | Actual CSV, JSON object/array and JSONL CLI ingestion; repeated CSV returned canonical batch; persisted checksums matched raw bytes |
| PostgreSQL integration | Not run | Deferred | |
| Lint/static checks | Passed | `python -m ruff check src tests database/migrations/versions`: All checks passed | |

## 6. Database and Data Status

- Configured default: project-local SQLite URL.
- Applied revisions: 0001_foundation, 0002_ingestion_metadata, and 0003_ingestion_retries on SQLite.
- Sample CSV: data/samples/sample_observations.csv.
- Sample catalog command registers metadata; `sentinel ingest csv` performs actual file ingestion.
- Raw files are stored under `data/raw/<format>/<dataset>/<batch-id>/` and are not overwritten by application operations.
- Backup/restore: not documented.

## 7. Performance Benchmarks

No benchmarks run. Large 10k/100k/1M runs remain opt-in and belong to later phases.

## 8. Recent Changes

| Date | Change | Files / Modules | Verification |
|---|---|---|---|
| 2026-12-19 | Phase 0/1 foundation and verification | src, database/migrations, tests, docs, pyproject.toml, README.md, REQUIREMENTS_TRACKER.md, CI workflow | 18 pytest passed in 3.57s; Ruff passed; pip check clean; Alembic check clean; main matches origin/main |
| 2026-12-20 | Phase 2 ingestion reliability review fixes | ingestion service/storage/readers, database migration 0003, CLI, tests and docs | 52 pytest passed; Ruff and pip check passed; fresh SQLite migration/check passed; CSV/JSON/JSONL CLI data and checksums verified; retry/concurrency tests passed |

## 9. Decisions and Assumptions

| Decision | Reason | Date |
|---|---|---|
| SQLite is the default development database; PostgreSQL remains full-demo target | Avoids requiring a database service on an 8 GB laptop while preserving an explicit PostgreSQL path | 2026-12-19 |
| CLI is the Phase 1 minimal application surface | Streamlit is specified for a later dashboard phase; this gives a working health/setup path without building a UI prematurely | 2026-12-19 |
| Local ingestion deduplicates on format, dataset name and SHA-256 | Repeated identical file requests should return their existing batch without creating another raw copy | 2026-12-19 |
| Batch claims use database leases; file parsing occurs outside long database transactions | SQLite and PostgreSQL share conditional row updates and unique keys; a one-hour expiry permits recovery after a worker stops | 2026-12-20 |
| Foundational schema is additive and intentionally incomplete | Future requirement entities will arrive with later migrations | 2026-12-19 |

## 10. Next Actions

1. Implement and verify REST API and PostgreSQL-source ingestion before marking Phase 2 complete.
2. Keep PostgreSQL runtime verification pending until a local PostgreSQL service is available.
3. Start Phase 3 only after the remaining Phase 2 connectors are complete.
