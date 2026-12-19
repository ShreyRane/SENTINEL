# SENTINEL Architecture

## Current phase boundary

Phase 0 and Phase 1 establish configuration, logging, a relational persistence foundation, migrations, and a small command-line interface. Business pipelines are intentionally deferred to later phases. The sample command registers source and dataset metadata; it does not claim to ingest or validate the CSV fixture.

## Runtime layers

- Presentation: current CLI; Streamlit is planned in a later dashboard phase.
- Application: command handlers call settings, database, and catalog services.
- Persistence: SQLAlchemy models and session factory; Alembic owns schema evolution.
- Storage: SQLite by default for local development; PostgreSQL is the full-demo target.
- Data: tracked sample fixture; generated raw and processed data are kept out of Git.

Airflow DAGs, if added, will invoke shared application services. They will not contain duplicate pipeline business logic.

## Lightweight development

The default install uses Python and a local SQLite file. Airflow, PostgreSQL, Spark, Prometheus, and Grafana are not started by default. Optional dependencies and service profiles will be introduced in the phases where their functionality is implemented.

## Initial workflow

    sentinel init
    sentinel health
    sentinel sample

`init` applies the baseline Alembic migration, `health` performs a database connectivity query, and `sample` idempotently registers one local source and dataset.

## Future flow

Sources -> ingestion batches -> immutable raw storage -> validation and quarantine -> anomaly events -> deterministic diagnosis and recovery -> persisted observability -> dashboard.

Raw storage and business workflow behavior are not implemented in this foundation phase.
