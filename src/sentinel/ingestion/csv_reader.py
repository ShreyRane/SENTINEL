"""Bounded-memory CSV inspection."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from sentinel.ingestion.errors import IngestionError


def inspect_csv(path: Path, encoding: str, chunksize: int) -> tuple[int, dict[str, object]]:
    """Read CSV in bounded chunks and return row count and observed schema."""
    try:
        with path.open("rb") as stream:
            if not stream.read(1):
                return 0, {"columns": [], "dtypes": {}}
        rows = 0
        schema: dict[str, str] = {}
        reader = pd.read_csv(path, encoding=encoding, chunksize=chunksize, on_bad_lines="error")
        for frame in reader:
            rows += len(frame)
            for column, dtype in frame.dtypes.items():
                schema[str(column)] = str(dtype)
        return rows, {"columns": list(schema), "dtypes": schema}
    except (UnicodeError, LookupError, pd.errors.ParserError, ValueError, OSError) as exc:
        raise IngestionError(f"CSV parsing failed: {exc}") from exc
