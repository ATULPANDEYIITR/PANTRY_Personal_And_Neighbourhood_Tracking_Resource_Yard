"""Deterministic expiry classification and first-expiring-first-out helpers."""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable


def classify_expiry(expires_on: str | None, *, today: date | None = None) -> str:
    if expires_on is None:
        return "undated"
    current = today or date.today()
    expiry = date.fromisoformat(expires_on)
    days = (expiry - current).days
    if days < 0:
        return "expired"
    if days == 0:
        return "expires_today"
    if days <= 7:
        return "expiring_soon"
    return "in_date"


def fifo_order(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return dated inventory lots first, ordered by earliest expiry."""
    return sorted(items, key=lambda item: (item.get("expires_on") is None, item.get("expires_on") or "9999-12-31", item.get("created_at", "")))
