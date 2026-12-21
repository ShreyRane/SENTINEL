"""Memory-bounded JSON object, array, and JSON Lines inspection."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TextIO

from sentinel.ingestion.errors import IngestionError

_READ_CHARS = 64 * 1024
_MAX_SCHEMA_KEYS = 100_000


class _JsonArrayStream:
    """Incrementally decode one JSON array value at a time."""

    def __init__(self, stream: TextIO, max_record_bytes: int) -> None:
        self.stream = stream
        self.max_record_bytes = max_record_bytes
        self.decoder = json.JSONDecoder()
        self.buffer = ""
        self.position = 0
        self.eof = False

    def _fill(self) -> bool:
        if self.eof:
            return False
        self.buffer = self.buffer[self.position :]
        self.position = 0
        chunk = self.stream.read(_READ_CHARS)
        if not chunk:
            self.eof = True
            return False
        self.buffer += chunk
        return True

    def _ensure_char(self) -> bool:
        while self.position >= len(self.buffer) and self._fill():
            pass
        return self.position < len(self.buffer)

    def skip_whitespace(self) -> None:
        while True:
            while self.position < len(self.buffer) and self.buffer[self.position].isspace():
                self.position += 1
            if self.position < len(self.buffer) or not self._fill():
                return

    def read_char(self) -> str | None:
        if not self._ensure_char():
            return None
        value = self.buffer[self.position]
        self.position += 1
        return value

    def read_value(self) -> Any:
        while True:
            start = self.position
            try:
                value, end = self.decoder.raw_decode(self.buffer, start)
            except json.JSONDecodeError as exc:
                if len(self.buffer) - start > self.max_record_bytes or not self._fill():
                    if len(self.buffer) - self.position > self.max_record_bytes:
                        raise IngestionError(
                            f"A JSON array item exceeds the configured {self.max_record_bytes}-byte limit"
                        )
                    raise IngestionError(f"Malformed JSON array: {exc.msg}") from exc
                continue

            # A number may be a valid prefix of a number split across reads.
            if end == len(self.buffer) and self._fill():
                continue
            encoded_size = len(self.buffer[start:end].encode("utf-8"))
            if encoded_size > self.max_record_bytes:
                raise IngestionError(
                    f"A JSON array item exceeds the configured {self.max_record_bytes}-byte limit"
                )
            self.position = end
            return value


def _add_shape(value: Any, columns: dict[str, None], record_types: set[str]) -> None:
    record_types.add(type(value).__name__)
    if isinstance(value, dict):
        for key in value:
            if key not in columns:
                if len(columns) >= _MAX_SCHEMA_KEYS:
                    raise IngestionError(f"JSON schema exceeds {_MAX_SCHEMA_KEYS} distinct fields")
                columns[key] = None


def _schema(columns: dict[str, None], record_types: set[str], kind: str) -> dict[str, object]:
    return {
        "columns": list(columns),
        "record_type": kind,
        "item_types": sorted(record_types),
        "mixed_record_types": len(record_types) > 1,
    }


def _inspect_array(path: Path, max_record_bytes: int) -> tuple[int, dict[str, object]]:
    columns: dict[str, None] = {}
    record_types: set[str] = set()
    count = 0
    with path.open("r", encoding="utf-8", newline="") as stream:
        reader = _JsonArrayStream(stream, max_record_bytes)
        reader.skip_whitespace()
        if reader.read_char() != "[":
            raise IngestionError("Malformed JSON: expected an array")
        reader.skip_whitespace()
        next_char = reader.read_char()
        if next_char == "]":
            reader.skip_whitespace()
            if reader.read_char() is not None:
                raise IngestionError("Malformed JSON: unexpected content after array")
            return 0, _schema(columns, record_types, "array")
        if next_char is None:
            raise IngestionError("Malformed JSON: array was not closed")
        reader.position -= 1

        while True:
            value = reader.read_value()
            _add_shape(value, columns, record_types)
            count += 1
            reader.skip_whitespace()
            separator = reader.read_char()
            if separator == "]":
                break
            if separator != ",":
                raise IngestionError("Malformed JSON array: expected ',' or ']' after item")
            reader.skip_whitespace()
            if reader.read_char() == "]":
                raise IngestionError("Malformed JSON array: trailing comma is not allowed")
            reader.position -= 1

        reader.skip_whitespace()
        if reader.read_char() is not None:
            raise IngestionError("Malformed JSON: unexpected content after array")
    return count, _schema(columns, record_types, "array")


def inspect_json(
    path: Path, is_jsonl: bool, *, max_record_bytes: int = 16 * 1024 * 1024
) -> tuple[int, str, dict[str, object]]:
    """Validate JSON while bounding memory by one JSON record.

    Arrays and JSONL are streamed record by record. A top-level object is one
    record and is rejected above ``max_record_bytes`` rather than fully loading
    an unexpectedly large document.
    """
    if max_record_bytes < 1:
        raise IngestionError("JSON max_record_bytes must be positive")
    try:
        if is_jsonl:
            count = 0
            columns: dict[str, None] = {}
            record_types: set[str] = set()
            with path.open("rb") as stream:
                line_number = 0
                while line := stream.readline(max_record_bytes + 2):
                    line_number += 1
                    content = line.rstrip(b"\r\n")
                    if len(content) > max_record_bytes or (
                        len(line) == max_record_bytes + 2 and not line.endswith(b"\n")
                    ):
                        raise IngestionError(
                            f"JSONL record at line {line_number} exceeds the configured "
                            f"{max_record_bytes}-byte limit"
                        )
                    if not content.strip():
                        continue
                    try:
                        value = json.loads(content)
                    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                        detail = exc.msg if isinstance(exc, json.JSONDecodeError) else str(exc)
                        raise IngestionError(f"Malformed JSONL at line {line_number}: {detail}") from exc
                    _add_shape(value, columns, record_types)
                    count += 1
            if not count:
                raise IngestionError("JSONL file is empty or contains no records")
            return count, "jsonl", _schema(columns, record_types, "jsonl")

        with path.open("r", encoding="utf-8", newline="") as stream:
            first = ""
            while not first:
                char = stream.read(1)
                if not char:
                    raise IngestionError("JSON file is empty")
                if not char.isspace():
                    first = char
            if first == "[":
                # The scanner expects to see the opening bracket itself.
                stream.seek(0)
                count, metadata = _inspect_array(path, max_record_bytes)
                return count, "array", metadata
            if path.stat().st_size > max_record_bytes:
                raise IngestionError(
                    f"A top-level JSON object exceeds the configured {max_record_bytes}-byte limit; "
                    "use a JSON array or JSONL file for large record sets"
                )
            stream.seek(0)
            value = json.load(stream)
        if not isinstance(value, dict):
            raise IngestionError("Unsupported JSON structure: expected a JSON object or array")
        columns: dict[str, None] = {}
        record_types: set[str] = set()
        _add_shape(value, columns, record_types)
        return 1, "object", _schema(columns, record_types, "object")
    except (UnicodeError, json.JSONDecodeError, OSError, RecursionError) as exc:
        raise IngestionError(f"JSON parsing failed: {exc}") from exc
