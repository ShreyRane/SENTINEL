"""Command-line entry points for foundation and local runtime checks."""

from __future__ import annotations

import argparse
import logging
import sys

from alembic import command
from alembic.config import Config
from sqlalchemy.exc import SQLAlchemyError

from sentinel.common.config import Settings
from sentinel.common.logging import configure_logging
from sentinel.database.engine import check_database, make_engine, make_session_factory
from sentinel.database.seed import seed_demo_catalog

logger = logging.getLogger("sentinel")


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = Settings.from_env(database_url=args.database_url)
        configure_logging(settings.log_level)
        if args.command == "init":
            _upgrade_database(settings)
            print("Database migrations applied.")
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
    except (OSError, ValueError, RuntimeError, SQLAlchemyError) as exc:
        logger.exception("Command failed", extra={"command": args.command})
        print(f"SENTINEL error: {exc}", file=sys.stderr)
        return 1
