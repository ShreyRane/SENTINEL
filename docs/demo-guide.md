# SENTINEL Demo Guide

## Local ingestion demo

1. Create and activate a Python virtual environment.
2. Install the project and development extra.
3. Run `sentinel init` and `sentinel health`.
4. Run `sentinel sample` twice to confirm catalog seeding is idempotent.
5. Ingest the checked-in CSV sample with `sentinel ingest csv data/samples/sample_observations.csv --dataset observations`.
6. Run the same command again to see the existing idempotent batch returned.
7. Try a JSON object, a JSON array, and a JSONL file with `sentinel ingest json path\to\events.json --dataset events`. JSONL can use `.jsonl` or `.ndjson` extensions.
8. Inspect `data/raw/<format>/<dataset>/<batch-id>/` and the SQLite `ingestion_batches` row. The stored bytes match the input and the recorded checksum is SHA-256.
9. Run `python -m pytest`.

The CLI prints batch ID, dataset, format, record count, checksum, raw location, and status. CSV reads use 50,000-row chunks by default; `--chunksize` changes that. JSON arrays and JSONL are streamed one record at a time. The schema records the union of object keys across all records and marks mixed item types. Top-level JSON objects and individual array/JSONL records are limited to 16 MiB by default; increase with `--max-record-bytes` if needed.

Batch states are `PENDING`, `PROCESSING`, `STORED`, `SUCCEEDED`, `FAILED_RETRYABLE`, and `FAILED_PERMANENT`. Retry the same command after a transient storage/database failure to reuse the same batch. A failed parse for unchanged bytes is permanent; change the input content to create a new batch. Processing claims use a one-hour database lease and expire if a worker stops. Attempt counts and error history are retained. Identical concurrent requests coordinate through the database and return one canonical batch. REST/database-source ingestion, quality checks, anomaly detection, diagnosis, recovery, Airflow, dbt, and dashboards remain future work.
