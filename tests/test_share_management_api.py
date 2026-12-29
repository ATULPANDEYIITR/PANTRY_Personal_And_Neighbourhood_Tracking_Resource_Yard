from __future__ import annotations

import io
import json

from pantry_personal_and_neighbourhood_tracking_resource_yard.config import Settings
from pantry_personal_and_neighbourhood_tracking_resource_yard.database import Database
from pantry_personal_and_neighbourhood_tracking_resource_yard.http import PantryApplication
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


def call(app, path, *, household):
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "CONTENT_LENGTH": "0",
        "CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(b""),
        "HTTP_X_HOUSEHOLD_ID": household,
    }
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(app(environ, start_response))
    return int(captured["status"].split()[0]), json.loads(body)


def test_claimed_and_owned_shares_are_household_scoped_and_private(tmp_path):
    db = Database(str(tmp_path / "share-management.sqlite3"))
    service = PantryService(db)
    app = PantryApplication(service, db, Settings(database_path=str(tmp_path / "share-management.sqlite3")))

    item = service.create_item(
        "donor-home",
        {"name": "Apples", "quantity": 4, "unit": "kg", "unit_cost": 90},
    )
    listing = service.create_share_listing(
        "donor-home",
        item["id"],
        quantity=1,
        pickup_area="Central market",
        notes="private donor note",
    )
    service.claim_share_listing(listing["id"], "recipient-home")

    status, recipient = call(app, "/api/v1/shares/claimed", household="recipient-home")
    assert status == 200
    assert [entry["id"] for entry in recipient["listings"]] == [listing["id"]]
    assert recipient["listings"][0]["status"] == "reserved"
    assert "household_id" not in recipient["listings"][0]
    assert "claimed_by_household_id" not in recipient["listings"][0]
    assert "item_id" not in recipient["listings"][0]
    assert "notes" not in recipient["listings"][0]

    status, donor = call(app, "/api/v1/shares/mine", household="donor-home")
    assert status == 200
    assert [entry["id"] for entry in donor["listings"]] == [listing["id"]]
    assert donor["listings"][0]["status"] == "reserved"
    assert "notes" not in donor["listings"][0]

    status, wrong_household = call(app, "/api/v1/shares/claimed", household="other-home")
    assert status == 200
    assert wrong_household["listings"] == []

    status, wrong_owner = call(app, "/api/v1/shares/mine", household="recipient-home")
    assert status == 200
    assert wrong_owner["listings"] == []
