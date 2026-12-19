# SENTINEL --- Master Project Requirements

**Project title:** SENTINEL --- Self-Healing Data Platform with
Automated Data Quality, Anomaly Detection and Data Observability\
**Document:** Master Requirements Specification\
**Version:** 1.0\
**Primary objective:** Build a functional, demonstrable, local-first
data reliability platform suitable for a Data Engineering portfolio and
technical interviews.

------------------------------------------------------------------------

## 1. Project Vision

SENTINEL is a data reliability and observability platform that ingests
data from multiple sources, validates its quality, detects anomalies and
pipeline failures, diagnoses likely causes, and performs safe, auditable
recovery actions.

This must be a real working application. Do not build a UI-only
prototype or simulate successful recovery without changing or validating
actual data.

The standout feature is a **Failure Simulation Lab**. It allows a user
to inject controlled data and pipeline failures, observe detection and
diagnosis, trigger safe recovery, and inspect the actual outcome in the
dashboard and audit history.

## 2. Goals and Success Criteria

The system must:

1.  Ingest data from CSV, JSON, REST API and PostgreSQL sources.
2.  Preserve an immutable copy of each raw ingestion batch.
3.  Validate schemas and data quality using configurable rules.
4.  Detect statistical, distribution, schema and volume anomalies.
5.  Track pipeline runs, task status, duration, retries and failures.
6.  Diagnose likely failure causes using deterministic, explainable
    rules.
7.  Perform safe recovery actions where a rule explicitly permits them.
8.  Quarantine records that cannot safely be repaired.
9.  Support reprocessing and backfills without creating duplicate
    results.
10. Record all important actions in an audit trail.
11. Expose operational metrics and a dashboard.
12. Include automated tests and reproducible setup instructions.

A feature is not complete merely because a page or class exists. It must
be connected to the working application and tested.

## 3. Constraints and Engineering Principles

-   The project must be free and open source; no paid cloud service, API
    key or hosted database may be required.
-   It must run locally on Windows.
-   Design for a laptop with 8 GB RAM and 512 GB SSD. Keep the default
    development mode lightweight.
-   Do not start every infrastructure service at once.
-   Use Pandas for small and medium local datasets. PySpark is optional
    and must run in bounded local mode.
-   PostgreSQL is the primary database for the full demonstration. An
    optional SQLite mode may be provided for lightweight development,
    but it must not silently replace PostgreSQL in the documented full
    setup.
-   Airflow, Spark, Prometheus and Grafana must be optional profiles or
    separately started services.
-   Do not download large pretrained models.
-   The core diagnosis and recovery logic must work offline and must not
    depend on an LLM.
-   Recovery must be deterministic, bounded, idempotent where possible,
    and auditable.
-   Never silently discard records or modify immutable raw data.
-   Clearly distinguish implemented, tested, partially implemented and
    planned features.
-   Do not claim a benchmark or test passed unless it was actually run.

## 4. Technology Stack

### Core

-   Python 3.11 or newer
-   SQL
-   Pandas and NumPy
-   SQLAlchemy
-   psycopg2
-   PostgreSQL
-   Alembic for database migrations
-   Pytest

### Data quality and transformations

-   Custom Python validation framework
-   Great Expectations where it adds useful functionality
-   dbt Core for SQL-based transformations and tests

### Anomaly detection

-   scikit-learn, including Isolation Forest
-   Statistical methods such as Z-score and robust thresholds
-   PSI and KS tests where suitable and statistically meaningful

### Orchestration and scale

-   Apache Airflow for optional orchestration
-   PySpark in local mode for optional larger-data processing

### Interface and observability

-   Streamlit
-   Plotly
-   Prometheus
-   Grafana OSS

### Packaging and automation

-   Docker and Docker Compose
-   Git and GitHub
-   GitHub Actions

Use compatible, pinned dependency versions. Avoid adding dependencies
without a clear use case.

## 5. High-Level Architecture

Use a layered architecture:

1.  **Source layer:** CSV, JSON, REST API and PostgreSQL connectors.
2.  **Ingestion layer:** source adapters, batch creation, metadata
    capture and raw storage.
3.  **Validation layer:** schema checks, quality rules and validation
    results.
4.  **Detection layer:** data-volume, statistical, distribution and
    freshness anomaly detection.
5.  **Processing layer:** cleaning, standardization and dbt
    transformations.
6.  **Orchestration layer:** pipeline and task execution, with optional
    Airflow integration.
7.  **Diagnosis layer:** deterministic failure classification and
    root-cause hints.
8.  **Recovery layer:** retries, deduplication, backfills, quarantine
    and reprocessing.
9.  **Persistence layer:** PostgreSQL repositories and migrations.
10. **Observability layer:** application metrics, logs and alerts.
11. **Presentation layer:** Streamlit dashboard and Failure Simulation
    Lab.

The dashboard and Airflow DAGs must call shared application services. Do
not duplicate business logic in UI callbacks or DAG files.

## 6. Data Ingestion

Implement connectors for:

-   CSV files
-   JSON files
-   REST APIs
-   PostgreSQL tables or queries

Each ingestion must create a unique batch ID and record at least:

-   Source ID and source type
-   Dataset name
-   Batch ID
-   Start and completion timestamps
-   File name or endpoint/table identifier, as applicable
-   Rows received
-   Ingestion status
-   Schema fingerprint or schema version
-   Error details, if any

For REST API ingestion, support configurable timeout, bounded retries
and exponential backoff. Include a local mock API so the project works
without internet access.

Validate file type and basic input safety. Handle malformed files and
API errors without crashing the whole application.

## 7. Raw Data and Batch Management

-   Store or preserve the original raw batch before transformations.
-   Raw data must be immutable from the application's perspective.
-   Assign a stable batch identifier and retain lineage to subsequent
    validation, processing and recovery records.
-   Support repeatable ingestion and duplicate-batch protection.
-   Track batch-level row counts and status.
-   Keep processed, rejected and quarantined records distinguishable.
-   Make reprocessing traceable to the original batch.

## 8. Data Quality Framework

Implement checks across the following dimensions:

  Dimension      Example checks                                  Initial score weight
  -------------- --------------------------------------------- ----------------------
  Completeness   Nulls, missing required fields                                   25%
  Uniqueness     Duplicate primary/business keys                                  20%
  Validity       Data types, ranges, allowed values, formats                      25%
  Consistency    Cross-field and cross-record rules                               15%
  Timeliness     Late, stale or missing time intervals                            15%

Weights must be configurable. Document how the quality score is
calculated and how a check contributes to it. Do not treat the score as
a universal standard.

Required validation capabilities:

-   Required-column checks
-   Missing-value checks
-   Duplicate checks
-   Type checks
-   Numeric range checks
-   Allowed-value checks
-   Timestamp parsing and ordering
-   Missing-interval checks for time-series data
-   Unexpected-interval checks
-   Configurable load-jump or numeric-change checks
-   Schema compatibility checks

Return structured validation results with rule ID, severity, affected
row count, sample offending records, explanation and recommended action.

## 9. Schema Management

-   Capture observed schemas and schema fingerprints.
-   Compare incoming schemas with the expected or previous accepted
    schema.
-   Detect added, removed, renamed and type-changed columns.
-   Permit explicitly configured backward-compatible changes.
-   Quarantine or reject incompatible changes rather than silently
    coercing data.
-   Record schema-change events and their impact.
-   Provide a clear way to approve or update an expected schema.

## 10. Anomaly Detection

Implement multiple complementary detectors:

### 10.1 Volume anomalies

Detect unexpected changes in row counts or batch volume relative to a
configurable baseline.

### 10.2 Statistical anomalies

Use Z-score or robust statistical thresholds for numeric columns.
Explain the baseline and threshold used.

### 10.3 Multivariate anomalies

Use Isolation Forest where there are enough suitable numeric
observations. Handle missing values and scaling explicitly.

### 10.4 Distribution drift

Provide PSI and/or Kolmogorov--Smirnov tests where appropriate. Document
limitations, sample-size considerations and baseline selection.

### 10.5 Freshness and time-series anomalies

Detect stale datasets, missing time intervals and unusual changes in
time-series values.

Every anomaly event should include:

-   Dataset and batch reference
-   Detector and version
-   Feature or metric affected
-   Observed value and baseline
-   Threshold or test statistic
-   Severity
-   Detection timestamp
-   Explanation and suggested next step

Use configurable severity levels such as INFO, LOW, MEDIUM, HIGH and
CRITICAL. Avoid claiming causality from an anomaly score alone.

## 11. Pipeline Orchestration and Monitoring

Track pipeline runs and individual task runs, including:

-   Pipeline and task identifiers
-   Run ID
-   Start/end timestamps and duration
-   Status
-   Retry count
-   Input and output row counts where relevant
-   Error type and message
-   Related batch and dataset

Build a simple internal orchestrator for the lightweight mode. Add
Airflow DAGs as an optional integration that invoke the same application
services.

Suggested DAG separation:

-   Ingestion DAG
-   Validation and quality DAG
-   Anomaly detection DAG
-   Transformation DAG
-   Monitoring or scheduled health-check DAG

Airflow must not be required to run the core demo.

## 12. Self-Healing and Recovery

Recovery must be rule-based and safe. Implement only actions that can be
performed reliably and verified.

Supported recovery actions:

1.  **Duplicate handling:** identify duplicates using configured keys
    and deterministic retention rules. Preserve raw data and record
    removed/retained counts.
2.  **API retry:** retry transient failures with bounded exponential
    backoff and timeouts.
3.  **Pipeline retry:** retry eligible failed tasks with a maximum
    attempt count.
4.  **Schema compatibility:** accept only configured safe changes;
    quarantine incompatible batches.
5.  **Missing or invalid records:** quarantine records that cannot be
    safely corrected.
6.  **Backfill:** reprocess a specified date or batch range with lineage
    and duplicate protection.
7.  **Reprocessing:** allow quarantined records to be revalidated after
    a rule or schema is corrected.
8.  **Checkpointing:** resume eligible work from a recorded checkpoint
    where supported.

Every recovery attempt must record:

-   Recovery ID and rule ID
-   Related pipeline run, batch and dataset
-   Action attempted
-   Reason and triggering issue
-   Start/end time
-   Status
-   Before/after counts or relevant evidence
-   Error details
-   Whether manual approval was required

Never automatically invent missing business values. Do not auto-fix
ambiguous schema changes. Make destructive or high-impact actions
require explicit approval.

## 13. Failure Diagnosis

Build an explainable, deterministic diagnosis engine. It should classify
common failures such as:

-   Source unavailable or API timeout
-   Authentication or connection failure
-   Malformed input file
-   Missing required columns
-   Incompatible schema change
-   Duplicate records
-   Missing or malformed values
-   Invalid ranges
-   Missing time intervals
-   Unexpected volume
-   Transformation failure
-   Database write failure
-   Resource or timeout failure

For each diagnosis, provide:

-   Failure category
-   Evidence used
-   Likely cause, clearly labelled as a hypothesis where appropriate
-   Affected dataset, batch and pipeline task
-   Severity
-   Suggested safe action
-   Whether automatic recovery is permitted

An optional LLM explanation layer may be added later, but core diagnosis
and recovery must work without it. The LLM must never directly execute
recovery actions.

## 14. Database Design

Use PostgreSQL for the full configuration. Create normalized tables with
appropriate primary keys, foreign keys, indexes, constraints and
timestamps.

At minimum, cover these entities (names may be adjusted if the final
design is documented):

-   `data_sources`
-   `datasets`
-   `ingestion_batches`
-   `dataset_schemas`
-   `pipeline_runs`
-   `pipeline_tasks`
-   `data_quality_results`
-   `data_quality_metrics`
-   `anomaly_events`
-   `quarantined_records`
-   `recovery_rules`
-   `recovery_attempts`
-   `failure_diagnostics`
-   `dataset_dependencies`
-   `system_alerts`
-   `audit_events`

Add supporting tables when needed. Document the ER diagram and important
design decisions.

Use Alembic migrations. Avoid relying on manual SQL setup that cannot be
reproduced.

## 15. Data Lineage and Dependencies

-   Track relationships between sources, datasets, batches, pipeline
    runs and downstream outputs.
-   Record which input batch or dataset produced a processed output.
-   Maintain a dataset dependency graph.
-   When a dataset fails, identify downstream datasets or tasks that may
    be affected.
-   Show lineage and impact in the dashboard where practical.

## 16. Dashboard and User Interface

Build a functional Streamlit application with these pages:

### 16.1 Overview

Show overall platform health, recent pipeline runs, quality scores,
active anomalies, failed runs and recent recovery outcomes.

### 16.2 Pipeline Monitoring

Show run history, task status, duration, retries, errors and batch
associations. Support filtering by date, dataset and status.

### 16.3 Data Quality

Show quality scores, dimension-level results, rule failures, affected
rows and validation history.

### 16.4 Anomaly Detection

Show anomaly events, detector, severity, affected features,
observed/baseline values and event history.

### 16.5 Failure Analysis

Show diagnosis, evidence, likely cause, impact and recommended action.

### 16.6 Self-Healing and Recovery

Show recovery rules, attempts, status, before/after evidence and
quarantined records. Provide safe controls for approved recovery and
reprocessing.

### 16.7 Data Source Management

Allow users to register and inspect local data sources and configure
dataset expectations. Do not expose secrets in the UI or logs.

### 16.8 Failure Simulation Lab

Provide controlled scenarios, an explanation of the injected fault, a
run button, live or refreshed status, and links to resulting validation,
anomaly, diagnosis and recovery records.

Use Plotly for useful charts. Keep the interface clean and operational
rather than decorative. The dashboard must read actual persisted
results.

## 17. Failure Simulation Lab --- Flagship Demonstration

Implement repeatable, isolated scenarios. At minimum:

1.  Duplicate records
2.  Missing required values
3.  Invalid numeric range
4.  Missing timestamp intervals
5.  Unexpected timestamp intervals
6.  Sudden numeric/load jump
7.  Unexpected row-count increase
8.  Unexpected row-count decrease
9.  Missing required column
10. Incompatible column type change
11. REST API timeout or temporary unavailability
12. Database or pipeline task failure

For each scenario:

-   Start from a known fixture or generate a fresh isolated dataset.
-   Record the scenario and generated batch/run ID.
-   Inject the failure in a controlled way.
-   Run the actual ingestion/validation/detection workflow.
-   Display the detected issue and diagnosis.
-   Execute only the permitted recovery action.
-   Verify the resulting data and status.
-   Show quarantined records where applicable.
-   Persist the complete event and recovery history.

The scenario must be resettable and repeatable. Do not overwrite user
data or production-like datasets.

## 18. Metrics and Alerts

Expose application metrics suitable for Prometheus, such as:

-   Total ingestion batches
-   Ingestion success/failure count
-   Pipeline run success/failure count
-   Pipeline duration
-   Rows ingested and processed
-   Validation failures
-   Quality score
-   Anomaly count by severity
-   Quarantined record count
-   Recovery success/failure count
-   API retry count

Provide an optional Prometheus/Grafana setup with example dashboard
configuration. The platform must still function when these services are
not running.

## 19. Logging and Auditability

-   Use structured application logs.
-   Include correlation identifiers such as batch ID and run ID.
-   Avoid logging passwords, tokens or sensitive source data.
-   Record important user actions and automated recovery actions.
-   Preserve enough evidence to explain why a decision was made.
-   Make failures visible; do not swallow exceptions without recording
    them.

## 20. Testing and Verification

Use Pytest. Include:

### Unit tests

-   Validators
-   Schema comparison
-   Anomaly detectors
-   Diagnosis rules
-   Recovery rules
-   Retry/backoff behaviour
-   Scoring calculations

### Integration tests

-   Ingestion to persistence
-   Validation result persistence
-   Detection event persistence
-   Diagnosis and recovery workflow
-   Dashboard data service queries where practical

### Reliability tests

-   Idempotent reprocessing
-   Duplicate-batch handling
-   Retry limits
-   Quarantine integrity
-   Recovery failure handling
-   Schema-change handling

### Failure simulation tests

Automate tests for all implemented simulation scenarios.

### Performance tests

Provide reproducible benchmark scripts for 10,000, 100,000 and (where
hardware permits) 1,000,000 rows. Report measured times and environment.
Do not make unsupported performance claims. Keep large benchmarks
opt-in.

Tests must run in lightweight mode where possible. Mark tests requiring
PostgreSQL, Airflow or other services clearly.

## 21. Docker and Runtime Profiles

Provide Docker Compose configurations or profiles that separate:

-   Lightweight application development
-   PostgreSQL-backed core demo
-   Full optional stack with Airflow, Prometheus and Grafana

Do not make the full stack start by default. Document approximate
resource requirements and how to start/stop each profile.

The core app should be usable without Docker if practical.

## 22. Repository Structure

Use a maintainable structure similar to:

``` text
SENTINEL/
├── README.md
├── MASTER_REQUIREMENTS.md
├── REQUIREMENTS_TRACKER.md
├── PROJECT_STATUS.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docker/
├── config/
├── data/
│   ├── samples/
│   ├── raw/
│   ├── processed/
│   └── quarantine/
├── docs/
│   ├── architecture.md
│   ├── database-design.md
│   ├── recovery-policy.md
│   └── demo-guide.md
├── src/
│   └── sentinel/
│       ├── common/
│       ├── database/
│       ├── ingestion/
│       ├── validation/
│       ├── anomaly_detection/
│       ├── processing/
│       ├── orchestration/
│       ├── diagnosis/
│       ├── recovery/
│       └── observability/
├── dashboard/
├── airflow/
│   └── dags/
├── dbt/
├── monitoring/
├── scripts/
└── tests/
    ├── unit/
    ├── integration/
    ├── reliability/
    └── simulation/
```

The final structure may differ if there is a sound architectural reason.
Keep modules cohesive and avoid a single oversized application file.

## 23. Configuration and Secrets

-   Use environment variables for credentials and environment-specific
    settings.
-   Provide `.env.example` with placeholders only.
-   Never commit real credentials.
-   Validate configuration at startup and provide helpful errors.
-   Use safe local defaults for demo data and mock services.
-   Keep thresholds and recovery policies configurable.

## 24. Documentation Requirements

The README must include:

-   Project overview and value proposition
-   Architecture diagram
-   Technology stack
-   Features and implementation status
-   Prerequisites
-   Installation and environment setup
-   Database setup and migrations
-   How to run the lightweight app
-   How to run the PostgreSQL demo
-   How to enable optional services
-   How to run tests
-   How to use the Failure Simulation Lab
-   Screenshots or demo evidence once the app exists
-   Known limitations and future improvements

Also document database design, quality scoring, anomaly methodology,
recovery safety rules and a short interview demo walkthrough.

## 25. Git and CI

-   Initialize a Git repository in the project directory.
-   Use meaningful commits.
-   Add `.gitignore` for virtual environments, caches, secrets,
    generated data and local databases.
-   Add GitHub Actions to install dependencies, lint/check code and run
    lightweight tests.
-   Keep CI independent of paid services.
-   Do not commit large generated datasets or secrets.

## 26. Development Phases

Build incrementally. Do not generate the entire platform in one
unverified pass.

### Phase 0 --- Project foundation

Repository, documentation skeleton, configuration, logging, package
layout and test setup.

### Phase 1 --- Core application foundation

Configuration, database abstraction, migrations, health check, sample
data and a minimal working app.

### Phase 2 --- Ingestion

CSV and JSON ingestion first, then mock REST API and PostgreSQL
connector; batch metadata and raw preservation.

### Phase 3 --- Data quality

Rule engine, schema validation, scoring, persisted results and tests.

### Phase 4 --- Anomaly detection

Volume, statistical, time-series and distribution detectors; persisted
events and tests.

### Phase 5 --- Pipeline tracking and diagnosis

Run/task tracking, deterministic failure classification and evidence.

### Phase 6 --- Safe self-healing

Deduplication, bounded retries, quarantine, reprocessing and backfill
with audit records.

### Phase 7 --- Failure Simulation Lab

Implement and test the twelve scenarios against the real workflows.

### Phase 8 --- Dashboard

Connect all pages to real services and persisted data.

### Phase 9 --- dbt and optional Airflow

Add transformations, tests and DAGs using shared application services.

### Phase 10 --- Optional Spark and observability stack

Add bounded Spark local processing, Prometheus metrics and Grafana
dashboards.

### Phase 11 --- Hardening and portfolio polish

Integration/reliability tests, documentation, screenshots, demo script
and reproducibility checks.

At the end of each phase, run relevant tests, update `PROJECT_STATUS.md`
and `REQUIREMENTS_TRACKER.md`, and report what is actually complete.

## 27. Acceptance Criteria

The project is acceptable as a working portfolio project when:

1.  A fresh clone can be set up using documented steps.
2.  The lightweight mode starts successfully on the target Windows
    environment.
3.  At least CSV and JSON ingestion work end-to-end.
4.  Raw batches and metadata are preserved.
5.  Quality checks produce persisted, inspectable results.
6.  At least volume and statistical anomaly detection work and are
    tested.
7.  Pipeline runs and failures are tracked.
8.  The diagnosis engine provides evidence-based classifications.
9.  At least the core recovery actions work safely and are audited.
10. Quarantined records can be inspected and reprocessed when
    appropriate.
11. The Failure Simulation Lab runs repeatable scenarios against actual
    workflows.
12. Dashboard values come from persisted application data.
13. Automated tests pass in the documented lightweight configuration.
14. PostgreSQL-backed setup is documented and tested if claimed as
    complete.
15. Optional infrastructure is clearly labelled and does not burden the
    default setup.
16. Documentation accurately describes limitations and completed
    features.

## 28. Instructions for the Coding Agent

Act as a senior data engineer and software architect. Before editing:

1.  Confirm the exact project workspace path.
2.  Inspect existing files and Git status.
3.  Read this entire `MASTER_REQUIREMENTS.md`.
4.  Do not modify files outside the SENTINEL project directory.
5.  Create or update `REQUIREMENTS_TRACKER.md` with requirement IDs,
    status, implementation location and test evidence.
6.  Create or update `PROJECT_STATUS.md` with phase, completed work,
    blockers and next steps.
7.  Propose a concise implementation plan for the current phase.
8.  Implement only the current phase unless explicitly instructed
    otherwise.
9.  Run tests and relevant commands.
10. Fix errors before claiming success.
11. Report files created/changed, commands run, test results, known
    limitations and exact next step.

Do not ask the user to manually write code. Make reasonable engineering
decisions, but document assumptions. If a requirement is ambiguous or
unsafe, explain the issue and choose the safest reversible approach.

**First task:** Initialize the repository and implement Phase 0 and
Phase 1 only. Do not attempt to build every feature at once. Ensure the
foundation is runnable and tested before proceeding.
