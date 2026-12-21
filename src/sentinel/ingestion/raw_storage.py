"""Append-only raw batch storage."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from pathlib import Path

from sentinel.ingestion.checksum import sha256_file
from sentinel.ingestion.errors import InvalidDatasetName, RawIntegrityError, RawStorageError


_DATASET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,159}$")


class RawStorage:
    """Store source bytes under data/raw using create-only promotion."""

    def __init__(self, data_root: Path) -> None:
        self.data_root = data_root.resolve()
        self.raw_root = (self.data_root / "raw").resolve()
        self.raw_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def validate_dataset(dataset: str) -> None:
        if not _DATASET_RE.fullmatch(dataset) or dataset in {".", ".."}:
            raise InvalidDatasetName(
                "Dataset name must contain only letters, digits, dot, underscore or hyphen"
            )

    @staticmethod
    def _remove_stale_staging(target_dir: Path, expected_raw_name: str) -> None:
        for entry in target_dir.iterdir():
            if entry.name.startswith(".incoming-") and entry.is_file() and not entry.is_symlink():
                entry.unlink()
            elif entry.name == expected_raw_name and entry.is_file() and not entry.is_symlink():
                continue
            elif not entry.name.startswith(".incoming-"):
                raise RawIntegrityError(
                    "Raw batch directory contains unexpected files; refusing to modify it"
                )
            else:
                raise RawIntegrityError("Unsafe stale staging entry found; refusing to remove it")

    def store(self, source: Path, file_format: str, dataset: str, batch_id: str, checksum: str) -> str:
        self.validate_dataset(dataset)
        target_lexical = self.raw_root / file_format / dataset / batch_id
        current = self.raw_root
        for component in (file_format, dataset, batch_id):
            current = current / component
            if current.is_symlink():
                raise RawStorageError("Symlink components are not allowed in raw batch paths")
        target_dir = target_lexical.resolve()
        if not target_dir.is_relative_to(self.raw_root):
            raise RawStorageError("Resolved raw storage path escaped the raw data root")
        if target_dir.exists() and not target_dir.is_dir():
            raise RawIntegrityError("Raw batch path is occupied by a non-directory; it was not replaced")
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"original{source.suffix.lower()}"
        if target.is_symlink():
            raise RawIntegrityError("Symlink raw files are not accepted")
        if target.exists():
            existing_digest, _ = sha256_file(target)
            if existing_digest != checksum:
                raise RawIntegrityError("An existing raw batch has different bytes; it was not replaced")
            self._remove_stale_staging(target_dir, target.name)
            return target.relative_to(self.data_root).as_posix()

        # A crashed copy can leave only private staging files. The caller owns
        # a database lease, so no active SENTINEL worker can be using these.
        self._remove_stale_staging(target_dir, target.name)
        temp_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(dir=target_dir, prefix=".incoming-", delete=False) as temporary:
                temp_name = temporary.name
                with source.open("rb") as incoming:
                    shutil.copyfileobj(incoming, temporary, length=1024 * 1024)
                temporary.flush()
                os.fsync(temporary.fileno())
            staged_digest, _ = sha256_file(Path(temp_name))
            if staged_digest != checksum:
                raise RawStorageError("Input file changed while it was being copied; stored bytes were discarded")
            # Hard-link creation is atomic and fails if the destination already exists.
            os.link(temp_name, target)
            Path(temp_name).unlink()
            temp_name = None
            return target.relative_to(self.data_root).as_posix()
        except Exception as exc:
            if temp_name:
                Path(temp_name).unlink(missing_ok=True)
            if isinstance(exc, (RawStorageError, RawIntegrityError)):
                raise
            raise RawStorageError(f"Raw file storage failed: {exc}") from exc
