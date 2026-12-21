"""Environment-backed settings for the lightweight SENTINEL runtime."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_url: str
    log_level: str
    project_root: Path

    @classmethod
    def from_env(cls, *, database_url: str | None = None) -> "Settings":
        root = Path(__file__).resolve().parents[3]
        url = database_url or os.getenv("SENTINEL_DATABASE_URL", "sqlite:///./data/sentinel.db")
        level = os.getenv("SENTINEL_LOG_LEVEL", "INFO").upper()
        if not url.startswith(("sqlite:///", "postgresql+psycopg2://")):
            raise ValueError("SENTINEL_DATABASE_URL must use sqlite:/// or postgresql+psycopg2://")
        if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("SENTINEL_LOG_LEVEL must be a standard Python log level")
        return cls(database_url=url, log_level=level, project_root=root)

    def resolved_database_url(self) -> str:
        """Resolve relative SQLite paths from the project root, independent of cwd."""
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix) or self.database_url.startswith("sqlite:////"):
            return self.database_url
        relative = self.database_url[len(prefix):]
        path = (self.project_root / relative).resolve()
        return f"sqlite:///{path.as_posix()}"

    @property
    def data_root(self) -> Path:
        """Root for raw and generated data, overridable for isolated local runs."""
        configured = os.getenv("SENTINEL_DATA_ROOT")
        if configured:
            path = Path(configured).expanduser()
            return (self.project_root / path).resolve() if not path.is_absolute() else path.resolve()
        return self.project_root / "data"
