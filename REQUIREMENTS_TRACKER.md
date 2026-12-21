# SENTINEL Requirements Tracker

Status values: Implemented and verified, Implemented but unverified, Partially implemented, Planned, Blocked.

| ID | Major requirement | Planned/current location | Status | Test or evidence |
|---|---|---|---|---|
| R01 | Functional local-first reliability platform and failure lab | src/sentinel; dashboard; future workflow modules | Planned | No workflow tests yet |
| R02 | CSV, JSON, REST, PostgreSQL ingestion | src/sentinel/ingestion; CLI ingest commands | Partially implemented | CSV, JSON object/array and JSONL local-file ingestion verified; REST API and PostgreSQL-source ingestion remain planned |
| R03 | Immutable raw batches, IDs, metadata, lineage | src/sentinel/ingestion; database models; migrations 0002–0003 | Partially implemented | UUID batches, SHA-256, create-only raw storage, retry leases/history, file/schema metadata, statuses and idempotency covered by tests; broader lineage remains planned |
| R04 | Configurable quality checks, scoring, quarantine | src/sentinel/validation (future) | Planned | Phase 3 |
| R05 | Schema capture, compatibility, approval | src/sentinel/validation (future); dataset_schemas migration | Planned | Later phase |
| R06 | Statistical, multivariate, volume, drift, freshness anomaly events | src/sentinel/anomaly_detection (future) | Planned | Phase 4 |
| R07 | Pipeline/task tracking, retries, internal orchestration | src/sentinel/orchestration (future); pipeline tables | Planned | Later phase |
| R08 | Deterministic failure diagnosis | src/sentinel/diagnosis (future) | Planned | Later phase |
| R09 | Safe, bounded, verified, auditable recovery and reprocessing | src/sentinel/recovery (future) | Planned | Later phase |
| R10 | PostgreSQL database, normalized schema and Alembic migrations | src/sentinel/database; database/migrations | Partially implemented | SQLite revisions 0001–0003 applied and checked; PostgreSQL server connection not tested |
| R11 | Source/dataset/batch lineage and dependency impact | database models; future lineage service | Partially implemented | Source, dataset and batch foreign keys exist; no dependency graph |
| R12 | Seven operational dashboard pages plus simulation lab | dashboard (future) | Planned | Phase 8 |
| R13 | Repeatable isolated failure simulation scenarios | tests/simulation; dashboard (future) | Planned | Phase 7 |
| R14 | Prometheus metrics and optional Grafana dashboards/alerts | monitoring; src/sentinel/observability (future) | Planned | Later phase |
| R15 | Structured logs, correlation IDs, audit trail, secret hygiene | src/sentinel/common/logging.py; audit_events | Partially implemented | JSON formatter unit test passed; schema exists; no business audit writers |
| R16 | Unit, integration, reliability, scenario, and measured scale tests | tests; scripts (future) | Partially implemented | Full suite has 52 passing tests, including retry, SQLite concurrency, pending/expired staging recovery, streamed JSON and schema-union cases; no benchmark claims |
| R17 | Lightweight/PostgreSQL/full runtime profiles and reproducible setup | pyproject.toml; README.md | Partially implemented | SQLite setup runs; Docker profiles and PostgreSQL service verification deferred |
| R18 | Secure environment settings, validation, safe defaults | src/sentinel/common/config.py; .env.example | Implemented and verified | Invalid scheme/log level and SQLite settings covered by passing tests |
| R19 | Architecture, database, recovery, demo and installation documentation | README.md; docs/ | Partially implemented | README, architecture and demo guide describe Phase 2; recovery/deployment documentation remains incomplete |
| R20 | Git hygiene and free GitHub CI | .gitignore; .github/workflows/ci.yml | Partially implemented | CI runs Ruff and pytest; local checks passed; 91b5d3c is present on main and origin/main |
| R21 | Phase 0 foundation | Package, config, logging, tests, docs | Implemented and verified | Foundation baseline: 18 tests passed on Windows Python 3.13.5; current full suite has 52 passing tests |
| R22 | Phase 1 core foundation: DB abstraction, migrations, health, sample, minimal app | Database, CLI, migration, fixture | Implemented and verified | SQLite foundation migration, health check and idempotent catalog seed retained; current full suite has 52 passing tests |
| R23 | Acceptance criteria across fresh setup and complete feature platform | README, tests, runtime | Planned | Acceptance suite not present |
| R24 | Requirement coverage, status accuracy, phased implementation | This tracker; PROJECT_STATUS.md | Implemented and verified | Local ingestion reliability status and evidence updated; REST/PostgreSQL-source ingestion remains planned and Phase 2 is in progress |

## Phase-to-requirement crosswalk

- Phase 0: R17-R20 and R24, plus configuration/logging foundations for R18-R19.
- Phase 1: R03, R10–R11, R15, R17–R19, R21–R22.
- Phase 2: R02–R03, R10, R16–R19 and R24 (local files only; API/database sources are still planned).
- Future phases: R04–R09, R12–R14 and end-to-end R23.

No requirement is marked complete solely because a placeholder or schema exists. Statuses must be updated with test evidence after verification.
