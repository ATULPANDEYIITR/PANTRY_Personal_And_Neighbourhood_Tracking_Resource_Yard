from datetime import date

from app.analytics.food_waste import summarize_food_waste
from app.expiry import classify_expiry, fifo_order
from app.services.expiry_prediction import rank_expiry_risk
from app.services.household_sharing import public_listing


def test_expiry_classification_and_fifo_order_are_deterministic():
    assert classify_expiry("2027-01-01", today=date(2026, 12, 28)) == "expiring_soon"
    assert classify_expiry(None, today=date(2026, 12, 28)) == "undated"
    items = [{"name": "later", "expires_on": "2027-01-05"}, {"name": "first", "expires_on": "2026-12-30"}]
    assert [item["name"] for item in fifo_order(items)] == ["first", "later"]


def test_expiry_risk_prioritisation_is_rules_based():
    items = [{"name": "Long date", "expires_on": "2027-02-01"}, {"name": "Soon", "expires_on": "2026-12-29"}]
    ranked = rank_expiry_risk(items, today=date(2026, 12, 28))
    assert ranked[0]["name"] == "Soon"
    assert ranked[0]["expiry_risk"] == "high"


def test_public_listing_projection_removes_private_fields():
    projected = public_listing({"id": "x", "item_name": "Bread", "quantity": 1,
                                "unit": "loaf", "pickup_area": "Market", "status": "open",
                                "household_id": "private", "notes": "private"})
    assert "household_id" not in projected and "notes" not in projected


def test_waste_metrics_ignore_non_waste_events():
    summary = summarize_food_waste([
        {"event_type": "wasted", "quantity_delta": -2, "unit_cost": 30},
        {"event_type": "consumed", "quantity_delta": -3, "unit_cost": 10},
    ])
    assert summary == {"waste_events": 1, "wasted_quantity": 2.0, "estimated_waste_value": 60.0}
