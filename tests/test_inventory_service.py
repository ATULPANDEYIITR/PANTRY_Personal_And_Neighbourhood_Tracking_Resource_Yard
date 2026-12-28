from __future__ import annotations

from datetime import date, timedelta

import pytest

from pantry_personal_and_neighbourhood_tracking_resource_yard.service import ConflictError, NotFoundError


def make_item(service, household="home-a", **overrides):
    payload = {"name": "Lentils", "quantity": 4, "unit": "kg", "low_stock_threshold": 1, "unit_cost": 80}
    payload.update(overrides)
    return service.create_item(household, payload)


def test_create_and_list_items_are_persistent(service):
    item = make_item(service)
    fetched = service.get_item("home-a", item["id"])
    assert fetched["name"] == "Lentils"
    assert fetched["quantity"] == 4
    assert service.list_items("home-a")[0]["id"] == item["id"]


def test_household_scope_prevents_cross_household_reads(service):
    item = make_item(service)
    with pytest.raises(NotFoundError):
        service.get_item("home-b", item["id"])
    assert service.list_items("home-b") == []


def test_input_validation_rejects_unknown_fields_and_invalid_quantity(service):
    with pytest.raises(ValueError):
        service.create_item("home-a", {"name": "Rice", "quantity": -1})
    with pytest.raises(ValueError):
        service.create_item("home-a", {"name": "Rice", "quantity": 1, "surprise": True})


def test_inventory_adjustments_and_negative_stock_guard(service):
    item = make_item(service)
    updated = service.adjust_stock("home-a", item["id"], event_type="consume", quantity=1.5)
    assert updated["quantity"] == 2.5
    with pytest.raises(ConflictError):
        service.adjust_stock("home-a", item["id"], event_type="waste", quantity=3)
    corrected = service.adjust_stock("home-a", item["id"], event_type="adjustment", quantity=-0.5)
    assert corrected["quantity"] == 2


def test_low_stock_and_expiry_reports(service):
    item = make_item(service, name="Milk", quantity=1, expires_on=(date.today() + timedelta(days=1)).isoformat())
    assert service.list_items("home-a", low_stock_only=True)[0]["id"] == item["id"]
    report = service.expiry_report("home-a", within_days=7)
    assert report[0]["expiry_status"] in {"expiring_soon", "expires_today"}


def test_audit_and_analytics_are_derived_from_inventory_events(service):
    item = make_item(service)
    service.adjust_stock("home-a", item["id"], event_type="consume", quantity=1)
    service.adjust_stock("home-a", item["id"], event_type="waste", quantity=0.5, note="spoiled")
    summary = service.analytics("home-a")
    assert summary["consumed_quantity"] == 1
    assert summary["wasted_quantity"] == 0.5
    assert summary["estimated_waste_value"] == 40
    assert len(service.audit_events("home-a")) == 3


def test_sharing_reserves_stock_and_fulfilment_creates_recipient_inventory(service):
    item = make_item(service)
    listing = service.create_share_listing("home-a", item["id"], quantity=1, pickup_area="North Sector")
    assert service.get_item("home-a", item["id"])["quantity"] == 3
    claimed = service.claim_share_listing(listing["id"], "home-b")
    assert claimed["status"] == "reserved"
    fulfilled = service.fulfill_share_listing(listing["id"], "home-b")
    assert fulfilled["status"] == "fulfilled"
    received = service.list_items("home-b")
    assert received[0]["name"] == "Lentils"
    assert received[0]["quantity"] == 1


def test_withdrawing_open_listing_returns_reserved_stock(service):
    item = make_item(service)
    listing = service.create_share_listing("home-a", item["id"], quantity=2, pickup_area="Market Road")
    service.withdraw_share_listing(listing["id"], "home-a")
    assert service.get_item("home-a", item["id"])["quantity"] == 4
    assert service.list_share_listings(status="withdrawn")[0]["status"] == "withdrawn"



def test_expired_stock_cannot_be_shared(service):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    item = make_item(service, expires_on=yesterday)
    with pytest.raises(ConflictError, match="expired items"):
        service.create_share_listing("home-a", item["id"], quantity=1, pickup_area="Community centre")


def test_donor_can_withdraw_reserved_listing_and_restore_stock(service):
    item = make_item(service)
    listing = service.create_share_listing("home-a", item["id"], quantity=1, pickup_area="Community centre")
    service.claim_share_listing(listing["id"], "home-b")
    withdrawn = service.withdraw_share_listing(listing["id"], "home-a")
    assert withdrawn["status"] == "withdrawn"
    assert withdrawn["claimed_by_household_id"] is None
    assert service.get_item("home-a", item["id"])["quantity"] == 4
    with pytest.raises(ConflictError):
        service.fulfill_share_listing(listing["id"], "home-b")
