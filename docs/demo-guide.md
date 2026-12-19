# SENTINEL Demo Guide

## Current foundation demo

1. Create and activate a Python virtual environment.
2. Install the project and development extra.
3. Run sentinel init.
4. Run sentinel health.
5. Run sentinel sample twice to confirm catalog seeding is idempotent.
6. Run sentinel sample-data --rows 24 to create a deterministic CSV fixture in data/samples.
7. Run python -m pytest.

Sample-data refuses to overwrite an existing fixture and is limited to 100,000 rows. This is a foundation demo only. It does not ingest the CSV or demonstrate quality checks, anomaly detection, diagnosis, recovery or dashboard flows. Those belong to later phases.
