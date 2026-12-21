"""Command-line entry points for foundation and local runtime checks."""

from __future__ import annotations

import argparse
import logging
import re
import sys

from alembic import command
from alembic.config import Config

from sentinel.common.config import Settings
from sentinel.common.logging import configure_logging
from sentinel.database.engine import check_database, make_engine, make_session_factory
from sentinel.database.seed import seed_demo_catalog
from sentinel.ingestion.errors import IngestionError
from sentinel.ingestion.service import IngestionService
from sentinel.sample_data import generate_sample_dataset

logger = logging.getLogger("sentinel")
_DATABASE_URL_RE = re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?://)[^\s'<>]+")


def _upgrade_database(settings: Settings) -> None:
    cfg = Config(str(settings.project_root / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", settings.resolved_database_url().replace("%", "%%"))
    command.upgrade(cfg, "head")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sentinel", description="SENTINEL local runtime")
    parser.add_argument("--database-url", help="Override SENTINEL_DATABASE_URL for this invocation")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Apply Alembic migrations to the configured database")
    sub.add_parser("health", help="Check database connectivity")
    sub.add_parser("sample", help="Register the deterministic sample source and dataset")
    sample_data = sub.add_parser("sample-data", help="Generate a deterministic sample CSV")
    sample_data.add_argument("--rows", type=int, default=24)
    sample_data.add_argument("--name", default="generated_observations.csv")
    ingest = sub.add_parser("ingest", help="Ingest a local CSV or JSON file into immutable raw storage")
    ingest_sub = ingest.add_subparsers(dest="ingest_format", required=True)
    csv_ingest = ingest_sub.add_parser("csv", help="Ingest a CSV file")
    csv_ingest.add_argument("file_path")
    csv_ingest.add_argument("--dataset", required=True)
    csv_ingest.add_argument("--encoding", default="utf-8")
    csv_ingest.add_argument("--chunksize", type=int, default=50_000)
    json_ingest = ingest_sub.add_parser("json", help="Ingest a JSON or JSONL file")
    json_ingest.add_argument("file_path")
    json_ingest.add_argument("--dataset", required=True)
    json_ingest.add_argument("--max-record-bytes", type=int, default=16 * 1024 * 1024)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    engine = None
    try:
        settings = Settings.from_env(database_url=args.database_url)
        configure_logging(settings.log_level)
        if args.command == "init":
            _upgrade_database(settings)
            print("Database migrations applied.")
            return 0
        if args.command == "sample-data":
            generated = generate_sample_dataset(
                project_root=settings.project_root, rows=args.rows, output_name=args.name
            )
            print(f"Generated {generated.row_count} rows: {generated.path.relative_to(settings.project_root)}")
            return 0

        if args.command == "ingest":
            _upgrade_database(settings)
            engine = make_engine(settings)
            factory = make_session_factory(engine)
            service = IngestionService(
                factory,
                settings.data_root,
                json_max_record_bytes=(
                    args.max_record_bytes if args.ingest_format == "json" else 16 * 1024 * 1024
                ),
            )
            try:
                if args.ingest_format == "csv":
                    result = service.ingest_csv(
                        args.file_path, args.dataset, encoding=args.encoding, chunksize=args.chunksize
                    )
                else:
                    result = service.ingest_json(args.file_path, args.dataset)
            except IngestionError as exc:
                raise RuntimeError(str(exc)) from exc
            print(f"Batch ID: {result.batch_id}")
            print(f"Dataset: {result.dataset_name}")
            print(f"File format: {result.file_format}")
            print(f"Records: {result.record_count}")
            print(f"SHA-256: {result.checksum or 'unavailable'}")
            print(f"Raw storage: {result.raw_uri or 'unavailable'}")
            print(f"Status: {result.status}{' (existing batch)' if result.reused else ''}")
            if result.error:
                print(f"Error: {result.error}", file=sys.stderr)
                return 1
            return 0

        engine = make_engine(settings)
        if args.command == "health":
            if not check_database(engine):
                raise RuntimeError("Database health check returned an unexpected result")
            print("SENTINEL database health: ok")
            return 0
        if args.command == "sample":
            _upgrade_database(settings)
            factory = make_session_factory(engine)
            with factory.begin() as session:
                source, dataset = seed_demo_catalog(session)
                source_name, dataset_name = source.name, dataset.name
            print(f"Sample catalog ready: source={source_name}, dataset={dataset_name}")
            return 0
        return 2
    except Exception as exc:
        safe_message = _DATABASE_URL_RE.sub(r"\1[connection-string-redacted]", str(exc))
        logger.error(
            "Command failed: %s: %s",
            type(exc).__name__,
            safe_message,
            extra={"command": args.command},
            exc_info=logger.isEnabledFor(logging.DEBUG),
        )
        if isinstance(exc, ModuleNotFoundError) and "psycopg2" in str(exc):
            print("SENTINEL error: PostgreSQL driver is missing; install the postgres extra.", file=sys.stderr)
        else:
            print(f"SENTINEL error ({type(exc).__name__}): {safe_message}", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()
