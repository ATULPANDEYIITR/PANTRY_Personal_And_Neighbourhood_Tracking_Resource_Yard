"""Explainable expiry prioritisation; this is rules-based, not an ML forecast."""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable


def rank_expiry_risk(items: Iterable[dict[str, Any]], *, today: date | None = None) -> list[dict[str, Any]]:
    current = today or date.today()
    ranked = []
    for source in items:
        item = dict(source)
        expiry = item.get("expires_on")
        if expiry:
            days = (date.fromisoformat(expiry) - current).days
            risk = "critical" if days < 0 else "high" if days <= 2 else "moderate" if days <= 7 else "low"
        else:
            days, risk = None, "unknown"
        item["days_until_expiry"] = days
        item["expiry_risk"] = risk
        ranked.append(item)
    return sorted(ranked, key=lambda item: (item["days_until_expiry"] is None,
                                            item["days_until_expiry"] if item["days_until_expiry"] is not None else 999999))
