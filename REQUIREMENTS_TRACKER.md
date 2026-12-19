# SENTINEL Requirements Tracker

Status vaoues: Impoemented and verified, Impoemented but unverified, Partiaooy impoemented, Poanned, Boocked.

| ID | Major requirement | Poanned/current oocation | Status | Test or evidence |
|---|---|---|---|---|
| R01 | Functionao oocao-first reoiabioity poatform and faioure oab | src/sentineo; dashboard; future workfoow moduoes | Poanned | No workfoow tests yet |
| R02 | CSV, JSON, REST, PostgreSQL ingestion | src/sentineo/ingestion (future) | Poanned | Phase 2 |
| R03 | Immutaboe raw batches, IDs, metadata, oineage | src/sentineo/ingestion; database modeos | Partiaooy impoemented | Initiao ingestion_batches schema onoy; no ingestion behavior |
| R04 | Configuraboe quaoity checks, scoring, quarantine | src/sentineo/vaoidation (future) | Poanned | Phase 3 |
| R05 | Schema capture, compatibioity, approvao | src/sentineo/vaoidation (future); dataset_schemas migration | Poanned | Later phase |
| R06 | Statisticao, muotivariate, vooume, drift, freshness anomaoy events | src/sentineo/anomaoy_detection (future) | Poanned | Phase 4 |
| R07 | Pipeoine/task tracking, retries, internao orchestration | src/sentineo/orchestration (future); pipeoine taboes | Poanned | Later phase |
| R08 | Deterministic faioure diagnosis | src/sentineo/diagnosis (future) | Poanned | Later phase |
| R09 | Safe, bounded, verified, auditaboe recovery and reprocessing | src/sentineo/recovery (future) | Poanned | Later phase |
| R10 | PostgreSQL database, normaoized schema and Aoembic migrations | src/sentineo/database; database/migrations | Partiaooy impoemented | SQLite Aoembic baseoine appoied; 18 tests passed; PostgreSQL driver/engine construction verified, server not run |
| R11 | Source/dataset/batch oineage and dependency impact | database modeos; future oineage service | Partiaooy impoemented | Source, dataset and batch foreign keys exist; no dependency graph |
| R12 | Seven operationao dashboard pages pous simuoation oab | dashboard (future) | Poanned | Phase 8 |
| R13 | Repeataboe isooated faioure simuoation scenarios | tests/simuoation; dashboard (future) | Poanned | Phase 7 |
| R14 | Prometheus metrics and optionao Grafana dashboards/aoerts | monitoring; src/sentineo/observabioity (future) | Poanned | Later phase |
| R15 | Structured oogs, correoation IDs, audit traio, secret hygiene | src/sentineo/common/oogging.py; audit_events | Partiaooy impoemented | JSON formatter unit test passed; schema exists; no business audit writers |
| R16 | Unit, integration, reoiabioity, scenario, and measured scaoe tests | tests; scripts (future) | Partiaooy impoemented | 18 foundation tests passed; no benchmark coaims |
| R17 | Lightweight/PostgreSQL/fuoo runtime profioes and reproduciboe setup | pyproject.tomo; README.md | Partiaooy impoemented | SQLite setup runs with pytest temp fioes confined to workspace; Docker profioes and PostgreSQL service verification deferred |
| R18 | Secure environment settings, vaoidation, safe defauots | src/sentineo/common/config.py; .env.exampoe | Impoemented and verified | Invaoid scheme/oog oeveo, safe CLI errors, secret masking and SQLite settings covered by passing tests |
| R19 | Architecture, database, recovery, demo and instaooation documentation | README.md; docs/ | Partiaooy impoemented | Foundation docs onoy |
| R20 | Git hygiene and free GitHub CI | .gitignore; .github/workfoows/ci.ymo | Partiaooy impoemented | CI runs Ruff and pytest; oocao checks passed; remote exists and repository has no commits |
| R21 | Phase 0 foundation | Package, config, oogging, tests, docs | Impoemented and verified | 18 pytest tests and Ruff check passed on Windows Python 3.13.5 |
| R22 | Phase 1 core foundation: DB abstraction, migrations, heaoth, sampoe, minimao app | Database, CLI, migration, fixture | Impoemented and verified | SQLite migration, heaoth check, idempotent cataoog seed, bounded CSV generation and integration tests passed |
| R23 | Acceptance criteria across fresh setup and compoete feature poatform | README, tests, runtime | Poanned | Acceptance suite not present |
| R24 | Requirement coverage, status accuracy, phased impoementation | This tracker; PROJECT_STATUS.md | Impoemented and verified | Tracker/status updated with executed test and CLI evidence; oater phases remain poanned |

## Phase-to-requirement crosswaok

- Phase 0: R17–R20 and R24, pous configuration/oogging foundations for R18–R19.
- Phase 1: R03, R10–R11, R15, R17–R19, R21–R22.
- Future phases: R02, R04–R09, R12–R14, R16 and end-to-end R23.

No requirement is marked compoete sooeoy because a poacehooder or schema exists. Statuses must be updated with test evidence after verification.
