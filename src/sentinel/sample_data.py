"""Bounded, deterministic sample dataset generation for local demonstrations."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


MAX_SAMPLE_ROWS = 100_000


@dataclass(frozen=True)
class GeneratedSample:
    path: Path
    row_count: int


def generate_sample_dataset(
    *, project_root: Path, rows: int = 24, output_name: str = "generated_observations.csv"
) -> GeneratedSample:
    """Generate a repeatable CSV fixture under data/samples without replacing files."""
    if isinstance(rows, bool) or not 1 <= rows <= MAX_SAMPLE_ROWS:
        raise ValueError(f"rows must be between 1 and {MAX_SAMPLE_ROWS}")
    name = Path(output_name)
    if name.name != output_name or name.suffix.lower() != ".csv" or output_name in {"", ".", ".."}:
        raise ValueError("output_name must be a plain .csv filename")

    root = project_root.resolve()
    sample_dir = root / "data" / "samples"
    resolved_dir = sample_dir.resolve()
    if not resolved_dir.is_relative_to(root):
        raise ValueError("sample output directory must remain inside the project")
    sample_dir.mkdir(parents=True, exist_ok=True)
    output_path = (sample_dir / name.name).resolve()
    if output_path.parent != resolved_dir:
        raise ValueError("sample output must remain inside data/samples")

    step = np.arange(rows, dtype=np.int64)
    hour = step % 24
    site = np.where((step // 24) % 2 == 0, "north", "south")
    site_offset = np.where(site == "north", 0.0, -1.5)
    temperature = 12.0 + 8.0 * np.sin((hour - 6) * (2.0 * np.pi / 24.0)) + site_offset
    load = 50.0 + 12.0 * np.sin((hour - 7) * (2.0 * np.pi / 24.0)) + site_offset * 0.5
    frame = pd.DataFrame(
        {
            "observed_at": pd.date_range("2026-01-01", periods=rows, freq="h", tz="UTC"),
            "site": site,
            "temperature_c": np.round(temperature, 2),
            "load_mw": np.round(load, 2),
        }
    )

    try:
        with output_path.open("x", encoding="utf-8", newline="") as stream:
            frame.to_csv(stream, index=False)
    except FileExistsError as exc:
        raise FileExistsError(f"Sample file already exists: {output_path.name}") from exc
    except OSError:
        output_path.unlink(missing_ok=True)
        raise
    return GeneratedSample(path=output_path, row_count=len(frame))
