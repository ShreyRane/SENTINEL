"""Ingestion batch and idempotency identifiers."""

from __future__ import annotations

import hashlib
from uuid import uuid4


def new_batch_id() -> str:
    return str(uuid4())


def make_idempotency_key(
    file_format: str, dataset_name: str, checksum: str, format_variant: str | None = None
) -> str:
    identity = f"{file_format}\0{dataset_name}\0{checksum}"
    if format_variant:
        identity += f"\0{format_variant}"
    value = identity.encode("utf-8")
    return hashlib.sha256(value).hexdigest()
