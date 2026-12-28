"""Food-waste metrics derived from inventory ledger events."""
from __future__ import annotations

from typing import Any, Iterable


def summarize_food_waste(events: Iterable[dict[str, Any]]) -> dict[str, float | int]:
    rows = [event for event in events if event.get("event_type") == "wasted"]
    quantity = sum(max(0.0, -float(event.get("quantity_delta", 0))) for event in rows)
    value = sum(max(0.0, -float(event.get("quantity_delta", 0))) * max(0.0, float(event.get("unit_cost", 0))) for event in rows)
    return {"waste_events": len(rows), "wasted_quantity": round(quantity, 3), "estimated_waste_value": round(value, 2)}
