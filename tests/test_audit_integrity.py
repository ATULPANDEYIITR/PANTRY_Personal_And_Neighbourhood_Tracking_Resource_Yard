from __future__ import annotations

import sqlite3
from pathlib import Path

from pantry_personal_and_neighbourhood_tracking_resource_yard.database import Database
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


def test_audit_chain_is_valid_and_sequences_are_household_scoped(service):
    item = service.create_item("house-a", {"name": "Rice", "quantity": 2, "unit": "kg"})
    service.adjust_stock("house-a", item["id"], event_type="consume", quantity=0.5)
    service.create_item("house-b", {"name": "Beans", "quantity": 1, "unit": "can"})

    report = service.verify_audit_chain("house-a")
    assert report == {
        "valid": True,
        "events_checked": 2,
        "first_invalid_event_id": None,
        "reason": None,
    }
    events = service.audit_events("house-a")
    assert [event["sequence"] for event in reversed(events)] == [1, 2]
    assert events[1]["previous_hash"] == ""
    assert events[0]["previous_hash"] == events[1]["event_hash"]
    assert service.verify_audit_chain("house-b")["events_checked"] == 1


def test_audit_tampering_is_detected(service):
    service.create_item("house-a", {"name": "Rice", "quantity": 2, "unit": "kg"})
    connection = service.database.connect()
    try:
        connection.execute("DROP TRIGGER IF EXISTS audit_events_no_update")
        connection.execute("UPDATE audit_events SET action = 'tampered' WHERE household_id = ?", ("house-a",))
    finally:
        connection.close()

    report = service.verify_audit_chain("house-a")
    assert report["valid"] is False
    assert report["events_checked"] == 0
    assert report["reason"] == "event_hash_mismatch"
    assert report["first_invalid_event_id"] is not None


def test_audit_rows_are_append_only(service):
    service.create_item("house-a", {"name": "Rice", "quantity": 2, "unit": "kg"})
    connection = service.database.connect()
    try:
        try:
            connection.execute("DELETE FROM audit_events")
        except sqlite3.IntegrityError as exc:
            assert "append-only" in str(exc)
        else:
            raise AssertionError("audit event deletion should be rejected")
    finally:
        connection.close()


def test_migration_backfills_existing_audit_rows(tmp_path):
    database_path = tmp_path / "legacy-v1.sqlite3"
    migration = (
        Path(__file__).resolve().parents[1]
        / "src"
        / "pantry_personal_and_neighbourhood_tracking_resource_yard"
        / "migrations"
        / "001_initial_schema.sql"
    )
    connection = sqlite3.connect(database_path)
    try:
        connection.executescript(migration.read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 1")
        connection.execute(
            """INSERT INTO audit_events
               (id, household_id, actor_id, action, resource_type, resource_id, details_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            ("legacy-event", "house-a", "legacy-actor", "item.created", "pantry_item",
             "legacy-item", "{}", "2026-01-01T00:00:00+00:00"),
        )
        connection.commit()
    finally:
        connection.close()

    database = Database(str(database_path))
    service = PantryService(database)
    report = service.verify_audit_chain("house-a")
    event = service.audit_events("house-a")[0]

    assert database.health()["schema_version"] == "2"
    assert report["valid"] is True
    assert report["events_checked"] == 1
    assert event["sequence"] == 1
    assert event["previous_hash"] == ""
    assert len(event["event_hash"]) == 64
