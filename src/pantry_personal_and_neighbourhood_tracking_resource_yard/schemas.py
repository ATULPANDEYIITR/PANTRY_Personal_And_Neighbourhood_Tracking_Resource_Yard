"""Strict input validation for PANTRY domain commands."""
from __future__ import annotations

import math
from datetime import date
from typing import Any

ITEM_FIELDS = {"name", "category", "quantity", "unit", "low_stock_threshold", "expires_on", "location", "unit_cost"}


def _text(value: Any, field: str, *, required: bool = False, maximum: int = 120) -> str | None:
    if value is None:
        if required:
            raise ValueError(f"{field} is required")
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text")
    result = value.strip()
    if required and not result:
        raise ValueError(f"{field} is required")
    if len(result) > maximum:
        raise ValueError(f"{field} must be at most {maximum} characters")
    return result or None


def _number(value: Any, field: str, *, minimum: float = 0.0, allow_zero: bool = True) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a number") from exc
    if not math.isfinite(number) or number < minimum or (not allow_zero and number == 0):
        qualifier = "greater than zero" if not allow_zero else f"at least {minimum:g}"
        raise ValueError(f"{field} must be {qualifier}")
    return number


def _date(value: Any, field: str = "expires_on") -> str | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} must use YYYY-MM-DD format")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValueError(f"{field} must use YYYY-MM-DD format") from exc


def normalize_item_payload(payload: Any) -> dict[str, Any]:
    """Validate and normalize the public item representation."""
    if not isinstance(payload, dict):
        raise ValueError("item payload must be a JSON object")
    unknown = set(payload) - ITEM_FIELDS
    if unknown:
        raise ValueError(f"unsupported item fields: {', '.join(sorted(unknown))}")
    return {
        "name": _text(payload.get("name"), "name", required=True, maximum=120),
        "category": _text(payload.get("category"), "category", maximum=60),
        "quantity": _number(payload.get("quantity"), "quantity", allow_zero=False),
        "unit": _text(payload.get("unit", "unit"), "unit", required=True, maximum=24),
        "low_stock_threshold": _number(payload.get("low_stock_threshold", 0), "low_stock_threshold"),
        "expires_on": _date(payload.get("expires_on")),
        "location": _text(payload.get("location"), "location", maximum=80),
        "unit_cost": _number(payload.get("unit_cost", 0), "unit_cost"),
    }


def normalize_household_id(value: Any) -> str:
    household_id = _text(value, "household_id", required=True, maximum=64)
    if not household_id or any(ord(char) < 32 for char in household_id):
        raise ValueError("household_id contains invalid characters")
    return household_id


def normalize_quantity(value: Any, *, field: str = "quantity", allow_zero: bool = False) -> float:
    return _number(value, field, allow_zero=allow_zero)


def normalize_adjustment(value: Any) -> float:
    """Accept a finite, non-zero signed quantity delta."""
    if isinstance(value, bool):
        raise ValueError("quantity must be a finite non-zero number")
    try:
        delta = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("quantity must be a finite non-zero number") from exc
    if not math.isfinite(delta) or delta == 0:
        raise ValueError("quantity must be a finite non-zero number")
    return delta
