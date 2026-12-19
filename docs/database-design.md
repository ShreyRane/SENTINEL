# Initial Database Design

The first Alembic revision creates four tables. It is intentionally a foundation schema, not the complete database required by MASTER_REQUIREMENTS.md.

| Table | Purpose | Key relationships |
|---|---|---|
| data_sources | Registered source metadata without credentials | One-to-many datasets and batches |
| datasets | Dataset identity under a source | Foreign key to data_sources; unique source/name |
| ingestion_batches | Future batch lineage and lifecycle metadata | Foreign keys to source and dataset; indexed by dataset/start time |
| audit_events | Foundation event history structure | Polymorphic entity reference for future actions |

IDs are UUID strings for SQLite/PostgreSQL compatibility. Timestamps are timezone-aware at the SQLAlchemy model layer. Secrets and raw record payloads are not stored in these tables. The database URL is read from SENTINEL_DATABASE_URL.

Later phases must extend this schema through additive migrations to cover quality results, metrics, schemas, runs/tasks, anomaly events, quarantine, recovery rules/attempts, diagnostics, dependencies, and alerts.
