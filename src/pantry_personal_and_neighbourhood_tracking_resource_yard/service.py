"""Transactional PANTRY application services backed by SQLite."""
from __future__ import annotations

import hmac
import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable
from uuid import uuid4

from .audit_integrity import event_digest
from .database import Database
from .models import ProjectRecord
from .schemas import normalize_adjustment, normalize_household_id, normalize_item_payload, normalize_quantity


class NotFoundError(LookupError):
    """Raised when a resource does not exist in the requested household."""


class ConflictError(RuntimeError):
    """Raised when a state transition is not valid for the current resource."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PantryService:
    """Implements household-scoped inventory, expiry, sharing, and analytics use cases."""

    def __init__(self, database: Database):
        self.database = database

    @staticmethod
    def _audit(connection: Any, household_id: str, actor_id: str, action: str,
               resource_type: str, resource_id: str, details: dict[str, Any] | None = None) -> None:
        previous = connection.execute(
            """SELECT sequence, event_hash FROM audit_events
               WHERE household_id = ? ORDER BY sequence DESC LIMIT 1""",
            (household_id,),
        ).fetchone()
        sequence = int(previous["sequence"]) + 1 if previous else 1
        previous_hash = str(previous["event_hash"]) if previous else ""
        event = {
            "id": str(uuid4()),
            "household_id": household_id,
            "actor_id": actor_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "details_json": json.dumps(details or {}, separators=(",", ":"), sort_keys=True),
            "created_at": utc_now(),
        }
        digest = event_digest(event, sequence, previous_hash)
        connection.execute(
            """INSERT INTO audit_events
               (id, household_id, actor_id, action, resource_type, resource_id, details_json,
                created_at, sequence, previous_hash, event_hash)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event["id"], household_id, actor_id, action, resource_type, resource_id,
             event["details_json"], event["created_at"], sequence, previous_hash, digest),
        )

    @staticmethod
    def _inventory_event(connection: Any, *, item: dict[str, Any], event_type: str,
                         delta: float, actor_id: str, note: str | None = None) -> None:
        connection.execute(
            """INSERT INTO inventory_events
               (id, item_id, household_id, event_type, quantity_delta, unit, unit_cost, note, actor_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(uuid4()), item["id"], item["household_id"], event_type, delta,
             item["unit"], item["unit_cost"], note, actor_id, utc_now()),
        )

    @staticmethod
    def _item_for_household(connection: Any, item_id: str, household_id: str) -> dict[str, Any]:
        row = connection.execute(
            "SELECT * FROM pantry_items WHERE id = ? AND household_id = ?", (item_id, household_id)
        ).fetchone()
        if row is None:
            raise NotFoundError("pantry item not found")
        return dict(row)

    def create_items(self, household_id: str, payloads: Iterable[dict[str, Any]], actor_id: str = "api-client") -> list[dict[str, Any]]:
        household_id = normalize_household_id(household_id)
        normalized = [normalize_item_payload(payload) for payload in payloads]
        if not normalized:
            raise ValueError("at least one item is required")
        if len(normalized) > 500:
            raise ValueError("a single import cannot contain more than 500 items")
        now = utc_now()
        created_ids: list[str] = []
        with self.database.transaction() as connection:
            for payload in normalized:
                item_id = str(uuid4())
                connection.execute(
                    """INSERT INTO pantry_items
                       (id, household_id, name, category, quantity, unit, low_stock_threshold,
                        expires_on, location, unit_cost, version, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                    (item_id, household_id, payload["name"], payload["category"], payload["quantity"],
                     payload["unit"], payload["low_stock_threshold"], payload["expires_on"],
                     payload["location"], payload["unit_cost"], now, now),
                )
                item = {"id": item_id, "household_id": household_id, **payload}
                self._inventory_event(connection, item=item, event_type="stocked", delta=payload["quantity"], actor_id=actor_id, note="initial stock")
                self._audit(connection, household_id, actor_id, "item.created", "pantry_item", item_id,
                            {"name": payload["name"], "quantity": payload["quantity"], "unit": payload["unit"]})
                created_ids.append(item_id)
            placeholders = ",".join("?" for _ in created_ids)
            rows = connection.execute(
                f"SELECT * FROM pantry_items WHERE household_id = ? AND id IN ({placeholders}) ORDER BY created_at, name",
                (household_id, *created_ids),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_item(self, household_id: str, payload: dict[str, Any], actor_id: str = "api-client") -> dict[str, Any]:
        return self.create_items(household_id, [payload], actor_id)[0]

    def get_item(self, household_id: str, item_id: str) -> dict[str, Any]:
        household_id = normalize_household_id(household_id)
        with self.database.transaction(immediate=False) as connection:
            return self._item_for_household(connection, item_id, household_id)

    def list_items(self, household_id: str, *, low_stock_only: bool = False,
                   include_expired: bool = True, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        household_id = normalize_household_id(household_id)
        if not 1 <= limit <= 200 or offset < 0:
            raise ValueError("limit must be 1-200 and offset cannot be negative")
        clauses = ["household_id = ?"]
        parameters: list[Any] = [household_id]
        if low_stock_only:
            clauses.append("quantity <= low_stock_threshold")
        if not include_expired:
            clauses.append("(expires_on IS NULL OR expires_on >= ?)")
            parameters.append(date.today().isoformat())
        query = "SELECT * FROM pantry_items WHERE " + " AND ".join(clauses)
        query += " ORDER BY CASE WHEN expires_on IS NULL THEN 1 ELSE 0 END, expires_on, name LIMIT ? OFFSET ?"
        parameters.extend([limit, offset])
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(query, parameters).fetchall()
        return [dict(row) for row in rows]

    def adjust_stock(self, household_id: str, item_id: str, *, event_type: str,
                     quantity: Any, actor_id: str = "api-client", note: str | None = None) -> dict[str, Any]:
        household_id = normalize_household_id(household_id)
        if event_type not in {"restock", "consume", "waste", "adjustment"}:
            raise ValueError("event_type must be restock, consume, waste, or adjustment")
        amount = normalize_adjustment(quantity) if event_type == "adjustment" else normalize_quantity(quantity)
        if note is not None and (not isinstance(note, str) or len(note) > 300):
            raise ValueError("note must be text of at most 300 characters")
        delta = amount if event_type in {"restock", "adjustment"} else -amount
        event_name = {"restock": "stocked", "consume": "consumed", "waste": "wasted", "adjustment": "adjusted"}[event_type]
        with self.database.transaction() as connection:
            item = self._item_for_household(connection, item_id, household_id)
            new_quantity = round(item["quantity"] + delta, 6)
            if new_quantity < 0:
                raise ConflictError("stock cannot become negative")
            connection.execute(
                "UPDATE pantry_items SET quantity = ?, version = version + 1, updated_at = ? WHERE id = ? AND household_id = ?",
                (new_quantity, utc_now(), item_id, household_id),
            )
            item["quantity"] = new_quantity
            self._inventory_event(connection, item=item, event_type=event_name, delta=delta, actor_id=actor_id, note=note)
            self._audit(connection, household_id, actor_id, f"inventory.{event_type}", "pantry_item", item_id,
                        {"quantity_delta": delta, "resulting_quantity": new_quantity, "note": note})
            row = connection.execute("SELECT * FROM pantry_items WHERE id = ?", (item_id,)).fetchone()
        return dict(row)

    def expiry_report(self, household_id: str, within_days: int = 7) -> list[dict[str, Any]]:
        household_id = normalize_household_id(household_id)
        if not 0 <= within_days <= 365:
            raise ValueError("within_days must be between 0 and 365")
        today = date.today()
        horizon = (today + timedelta(days=within_days)).isoformat()
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(
                """SELECT * FROM pantry_items WHERE household_id = ? AND quantity > 0
                   AND expires_on IS NOT NULL AND expires_on <= ? ORDER BY expires_on, name""",
                (household_id, horizon),
            ).fetchall()
        report = []
        for row in rows:
            item = dict(row)
            days_left = (date.fromisoformat(item["expires_on"]) - today).days
            item["days_until_expiry"] = days_left
            item["expiry_status"] = "expired" if days_left < 0 else "expires_today" if days_left == 0 else "expiring_soon"
            report.append(item)
        return report

    def create_share_listing(self, household_id: str, item_id: str, *, quantity: Any,
                             pickup_area: str, notes: str | None = None,
                             actor_id: str = "api-client") -> dict[str, Any]:
        household_id = normalize_household_id(household_id)
        amount = normalize_quantity(quantity)
        if not isinstance(pickup_area, str) or not pickup_area.strip() or len(pickup_area.strip()) > 120:
            raise ValueError("pickup_area is required and must be at most 120 characters")
        if notes is not None and (not isinstance(notes, str) or len(notes) > 500):
            raise ValueError("notes must be text of at most 500 characters")
        listing_id = str(uuid4())
        now = utc_now()
        with self.database.transaction() as connection:
            item = self._item_for_household(connection, item_id, household_id)
            if item["expires_on"] and item["expires_on"] < date.today().isoformat():
                raise ConflictError("expired items cannot be offered for sharing")
            if amount > item["quantity"]:
                raise ConflictError("share quantity exceeds available stock")
            connection.execute(
                "UPDATE pantry_items SET quantity = ?, version = version + 1, updated_at = ? WHERE id = ?",
                (round(item["quantity"] - amount, 6), now, item_id),
            )
            item["quantity"] = round(item["quantity"] - amount, 6)
            self._inventory_event(connection, item=item, event_type="share_reserved", delta=-amount,
                                  actor_id=actor_id, note="neighbourhood share listing")
            connection.execute(
                """INSERT INTO share_listings
                   (id, item_id, household_id, item_name, quantity, unit, pickup_area, notes, status,
                    claimed_by_household_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', NULL, ?, ?)""",
                (listing_id, item_id, household_id, item["name"], amount, item["unit"], pickup_area.strip(), notes, now, now),
            )
            self._audit(connection, household_id, actor_id, "share.created", "share_listing", listing_id,
                        {"item_id": item_id, "quantity": amount, "pickup_area": pickup_area.strip()})
            row = connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone()
        return dict(row)

    def list_share_listings(self, *, status: str = "open", limit: int = 100) -> list[dict[str, Any]]:
        if status not in {"open", "reserved", "fulfilled", "withdrawn", "all"}:
            raise ValueError("invalid share listing status")
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self.database.transaction(immediate=False) as connection:
            if status == "all":
                rows = connection.execute("SELECT * FROM share_listings ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            else:
                rows = connection.execute("SELECT * FROM share_listings WHERE status = ? ORDER BY created_at DESC LIMIT ?", (status, limit)).fetchall()
        return [{key: row[key] for key in ("id", "item_name", "quantity", "unit", "pickup_area", "status", "created_at")}
                for row in rows]

    def list_claimed_share_listings(self, household_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """List reserved neighbourhood shares claimed by the selected household."""
        household_id = normalize_household_id(household_id)
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(
                """SELECT * FROM share_listings
                   WHERE claimed_by_household_id = ? AND status = 'reserved'
                   ORDER BY updated_at DESC LIMIT ?""",
                (household_id, limit),
            ).fetchall()
        fields = ("id", "item_name", "quantity", "unit", "pickup_area", "status", "created_at")
        return [{field: row[field] for field in fields} for row in rows]

    def list_household_share_listings(self, household_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """List the selected household's own share listings, without private notes."""
        household_id = normalize_household_id(household_id)
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(
                """SELECT * FROM share_listings WHERE household_id = ?
                   ORDER BY updated_at DESC LIMIT ?""",
                (household_id, limit),
            ).fetchall()
        fields = ("id", "item_name", "quantity", "unit", "pickup_area", "status", "created_at")
        return [{field: row[field] for field in fields} for row in rows]

    def claim_share_listing(self, listing_id: str, claimant_household_id: str,
                            actor_id: str = "api-client") -> dict[str, Any]:
        claimant = normalize_household_id(claimant_household_id)
        with self.database.transaction() as connection:
            row = connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone()
            if row is None:
                raise NotFoundError("share listing not found")
            listing = dict(row)
            if listing["status"] != "open":
                raise ConflictError("only open listings can be reserved")
            if listing["household_id"] == claimant:
                raise ConflictError("a household cannot claim its own listing")
            connection.execute(
                "UPDATE share_listings SET status = 'reserved', claimed_by_household_id = ?, updated_at = ? WHERE id = ?",
                (claimant, utc_now(), listing_id),
            )
            self._audit(connection, listing["household_id"], actor_id, "share.reserved", "share_listing", listing_id,
                        {"claimant_household_id": claimant})
            return dict(connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone())

    def fulfill_share_listing(self, listing_id: str, claimant_household_id: str,
                              actor_id: str = "api-client") -> dict[str, Any]:
        claimant = normalize_household_id(claimant_household_id)
        now = utc_now()
        with self.database.transaction() as connection:
            row = connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone()
            if row is None:
                raise NotFoundError("share listing not found")
            listing = dict(row)
            if listing["status"] != "reserved" or listing["claimed_by_household_id"] != claimant:
                raise ConflictError("listing must be reserved by this household before fulfilment")
            source = connection.execute("SELECT * FROM pantry_items WHERE id = ?", (listing["item_id"],)).fetchone()
            if source is None:
                raise ConflictError("source pantry item is no longer available")
            source_item = dict(source)
            if source_item["expires_on"] and source_item["expires_on"] < date.today().isoformat():
                raise ConflictError("expired items cannot be transferred")
            received_id = str(uuid4())
            connection.execute(
                """INSERT INTO pantry_items
                   (id, household_id, name, category, quantity, unit, low_stock_threshold, expires_on,
                    location, unit_cost, version, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, 0, ?, NULL, ?, 1, ?, ?)""",
                (received_id, claimant, source_item["name"], source_item["category"], listing["quantity"],
                 listing["unit"], source_item["expires_on"], source_item["unit_cost"], now, now),
            )
            received_item = {"id": received_id, "household_id": claimant, "unit": listing["unit"], "unit_cost": source_item["unit_cost"]}
            self._inventory_event(connection, item=received_item, event_type="share_received", delta=listing["quantity"], actor_id=actor_id)
            connection.execute("UPDATE share_listings SET status = 'fulfilled', updated_at = ? WHERE id = ?", (now, listing_id))
            self._audit(connection, listing["household_id"], actor_id, "share.fulfilled", "share_listing", listing_id,
                        {"recipient_household_id": claimant, "quantity": listing["quantity"]})
            self._audit(connection, claimant, actor_id, "share.received", "pantry_item", received_id,
                        {"source_listing_id": listing_id, "quantity": listing["quantity"]})
            return dict(connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone())

    def withdraw_share_listing(self, listing_id: str, household_id: str,
                               actor_id: str = "api-client") -> dict[str, Any]:
        household = normalize_household_id(household_id)
        now = utc_now()
        with self.database.transaction() as connection:
            row = connection.execute("SELECT * FROM share_listings WHERE id = ? AND household_id = ?", (listing_id, household)).fetchone()
            if row is None:
                raise NotFoundError("share listing not found")
            listing = dict(row)
            if listing["status"] not in {"open", "reserved"}:
                raise ConflictError("only open or reserved listings can be withdrawn")
            item = self._item_for_household(connection, listing["item_id"], household)
            quantity = round(item["quantity"] + listing["quantity"], 6)
            connection.execute("UPDATE pantry_items SET quantity = ?, version = version + 1, updated_at = ? WHERE id = ?",
                               (quantity, now, listing["item_id"]))
            item["quantity"] = quantity
            self._inventory_event(connection, item=item, event_type="share_released", delta=listing["quantity"],
                                  actor_id=actor_id, note="share listing withdrawn")
            connection.execute("UPDATE share_listings SET status = 'withdrawn', claimed_by_household_id = NULL, updated_at = ? WHERE id = ?", (now, listing_id))
            self._audit(connection, household, actor_id, "share.withdrawn", "share_listing", listing_id,
                        {"quantity_returned": listing["quantity"]})
            return dict(connection.execute("SELECT * FROM share_listings WHERE id = ?", (listing_id,)).fetchone())

    def analytics(self, household_id: str, *, period_days: int = 30) -> dict[str, Any]:
        household_id = normalize_household_id(household_id)
        if not 1 <= period_days <= 365:
            raise ValueError("period_days must be between 1 and 365")
        today = date.today()
        soon = (today + timedelta(days=7)).isoformat()
        since = (datetime.now(timezone.utc) - timedelta(days=period_days)).isoformat(timespec="seconds")
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute("SELECT * FROM pantry_items WHERE household_id = ?", (household_id,)).fetchall()
            events = connection.execute(
                "SELECT event_type, quantity_delta, unit_cost FROM inventory_events WHERE household_id = ? AND created_at >= ?",
                (household_id, since),
            ).fetchall()
            categories = connection.execute(
                """SELECT COALESCE(category, 'Uncategorised') AS category, COUNT(*) AS item_lots,
                   ROUND(SUM(quantity), 3) AS quantity FROM pantry_items WHERE household_id = ?
                   GROUP BY COALESCE(category, 'Uncategorised') ORDER BY category""", (household_id,)
            ).fetchall()
        items = [dict(row) for row in rows]
        event_rows = [dict(row) for row in events]
        consumed = sum(-event["quantity_delta"] for event in event_rows if event["event_type"] == "consumed")
        wasted_events = [event for event in event_rows if event["event_type"] == "wasted"]
        wasted = sum(-event["quantity_delta"] for event in wasted_events)
        wasted_value = sum(-event["quantity_delta"] * event["unit_cost"] for event in wasted_events)
        return {
            "household_id": household_id,
            "period_days": period_days,
            "generated_at": utc_now(),
            "item_lots": len(items),
            "total_quantity": round(sum(item["quantity"] for item in items), 3),
            "estimated_inventory_value": round(sum(item["quantity"] * item["unit_cost"] for item in items), 2),
            "low_stock_lots": sum(item["quantity"] <= item["low_stock_threshold"] for item in items),
            "expired_lots": sum(bool(item["expires_on"] and item["expires_on"] < today.isoformat() and item["quantity"] > 0) for item in items),
            "expiring_within_7_days": sum(bool(item["expires_on"] and today.isoformat() <= item["expires_on"] <= soon and item["quantity"] > 0) for item in items),
            "consumed_quantity": round(consumed, 3),
            "wasted_quantity": round(wasted, 3),
            "estimated_waste_value": round(wasted_value, 2),
            "category_breakdown": [dict(row) for row in categories],
        }

    def audit_events(self, household_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        household_id = normalize_household_id(household_id)
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events WHERE household_id = ? ORDER BY sequence DESC LIMIT ?",
                (household_id, limit),
            ).fetchall()
        result = []
        for row in rows:
            event = dict(row)
            event["details"] = json.loads(event.pop("details_json"))
            result.append(event)
        return result


    def verify_audit_chain(self, household_id: str) -> dict[str, Any]:
        """Verify event ordering, linkage, and canonical digests for one household."""
        household_id = normalize_household_id(household_id)
        with self.database.transaction(immediate=False) as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events WHERE household_id = ? ORDER BY sequence ASC",
                (household_id,),
            ).fetchall()

        expected_sequence = 1
        previous_hash = ""
        checked = 0
        for row in rows:
            event = dict(row)
            if event["sequence"] != expected_sequence:
                return {
                    "valid": False,
                    "events_checked": checked,
                    "first_invalid_event_id": event["id"],
                    "reason": "sequence_mismatch",
                }
            if not hmac.compare_digest(event["previous_hash"], previous_hash):
                return {
                    "valid": False,
                    "events_checked": checked,
                    "first_invalid_event_id": event["id"],
                    "reason": "previous_hash_mismatch",
                }
            expected_hash = event_digest(event, expected_sequence, previous_hash)
            if not hmac.compare_digest(event["event_hash"], expected_hash):
                return {
                    "valid": False,
                    "events_checked": checked,
                    "first_invalid_event_id": event["id"],
                    "reason": "event_hash_mismatch",
                }
            previous_hash = event["event_hash"]
            expected_sequence += 1
            checked += 1

        return {
            "valid": True,
            "events_checked": checked,
            "first_invalid_event_id": None,
            "reason": None,
        }

class ProjectService:
    """Backward-compatible in-memory facade retained for existing scaffold callers."""
    def __init__(self):
        self._records: dict[str, ProjectRecord] = {}

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        record = ProjectRecord(data=dict(payload))
        self._records[record.id] = record
        return {"id": record.id, **record.data}

    def get(self, record_id: str) -> dict[str, Any]:
        record = self._records.get(record_id)
        if record is None:
            raise KeyError(f"Record not found: {record_id}")
        return {"id": record.id, **record.data}

    def list(self) -> list[dict[str, Any]]:
        return [{"id": record.id, **record.data} for record in self._records.values()]
