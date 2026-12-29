"""Canonical hashing helpers for the household-scoped audit event chain."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping


_HASHED_FIELDS = (
    "id",
    "household_id",
    "actor_id",
    "action",
    "resource_type",
    "resource_id",
    "details_json",
    "created_at",
)


def event_digest(event: Mapping[str, Any], sequence: int, previous_hash: str) -> str:
    """Return a deterministic SHA-256 digest for one event and its chain position."""
    payload = {field: event[field] for field in _HASHED_FIELDS}
    payload["sequence"] = int(sequence)
    payload["previous_hash"] = previous_hash
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
