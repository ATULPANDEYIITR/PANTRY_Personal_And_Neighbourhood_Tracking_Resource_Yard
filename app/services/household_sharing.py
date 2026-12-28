"""Neighbourhood-safe projections for household surplus listings."""
from __future__ import annotations

from typing import Any

PUBLIC_LISTING_FIELDS = ("id", "item_name", "quantity", "unit", "pickup_area", "status", "created_at")


def public_listing(listing: dict[str, Any]) -> dict[str, Any]:
    """Return only fields intended for a shared neighbourhood listing."""
    return {field: listing[field] for field in PUBLIC_LISTING_FIELDS if field in listing}
