from __future__ import annotations

import io
import json

from pantry_personal_and_neighbourhood_tracking_resource_yard.config import Settings
from pantry_personal_and_neighbourhood_tracking_resource_yard.database import Database
from pantry_personal_and_neighbourhood_tracking_resource_yard.http import PantryApplication
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


def call_wsgi(app, path, *, method="GET", payload=None, household="home-api", token=None, query=""):
    body = json.dumps(payload).encode("utf-8") if payload is not None else b""
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "CONTENT_LENGTH": str(len(body)),
        "CONTENT_TYPE": "application/json",
        "wsgi.input": io.BytesIO(body),
        "HTTP_X_HOUSEHOLD_ID": household,
    }
    if token:
        environ["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    output = b"".join(app(environ, start_response))
    return int(captured["status"].split()[0]), json.loads(output), captured["headers"]


def test_health_and_inventory_api(tmp_path):
    db = Database(str(tmp_path / "api.sqlite3"))
    app = PantryApplication(PantryService(db), db, Settings(database_path=str(tmp_path / "api.sqlite3")))
    status, health, _ = call_wsgi(app, "/health")
    assert status == 200 and health["database"] == "ok"
    status, created, _ = call_wsgi(app, "/api/v1/items", method="POST", payload={"name": "Beans", "quantity": 2, "unit": "cans"})
    assert status == 201
    item_id = created["item"]["id"]
    status, listing, _ = call_wsgi(app, "/api/v1/items")
    assert status == 200 and listing["items"][0]["id"] == item_id
    status, analytics, _ = call_wsgi(app, "/api/v1/analytics")
    assert status == 200 and analytics["item_lots"] == 1


def test_bearer_auth_is_required_when_configured(tmp_path):
    db = Database(str(tmp_path / "auth.sqlite3"))
    settings = Settings(database_path=str(tmp_path / "auth.sqlite3"), api_token="strong-test-token")
    app = PantryApplication(PantryService(db), db, settings)
    status, payload, _ = call_wsgi(app, "/api/v1/items")
    assert status == 401 and payload["error"]["code"] == "unauthorized"
    status, _, _ = call_wsgi(app, "/api/v1/items", token="strong-test-token")
    assert status == 200


def test_neighbourhood_feed_does_not_expose_private_household_fields(tmp_path):
    db = Database(str(tmp_path / "share.sqlite3"))
    service = PantryService(db)
    item = service.create_item("giver", {"name": "Apples", "quantity": 3, "unit": "kg"})
    service.create_share_listing("giver", item["id"], quantity=1, pickup_area="Central market", notes="call private number")
    app = PantryApplication(service, db, Settings(database_path=str(tmp_path / "share.sqlite3")))
    status, result, _ = call_wsgi(app, "/api/v1/shares")
    assert status == 200
    listing = result["listings"][0]
    assert "household_id" not in listing and "notes" not in listing and "item_id" not in listing


def test_oversized_body_is_rejected(tmp_path):
    db = Database(str(tmp_path / "limit.sqlite3"))
    settings = Settings(database_path=str(tmp_path / "limit.sqlite3"), max_request_bytes=1024)
    app = PantryApplication(PantryService(db), db, settings)
    body = b"x" * 1025
    environ = {"REQUEST_METHOD": "POST", "PATH_INFO": "/api/v1/items", "CONTENT_LENGTH": str(len(body)),
               "CONTENT_TYPE": "application/json", "wsgi.input": io.BytesIO(body), "HTTP_X_HOUSEHOLD_ID": "home"}
    captured = {}
    result = b"".join(app(environ, lambda status, headers: captured.update(status=status)))
    assert captured["status"].startswith("413")
    assert json.loads(result)["error"]["code"] == "payload_too_large"


def test_household_token_cannot_access_another_household(tmp_path):
    db = Database(str(tmp_path / "household-auth.sqlite3"))
    settings = Settings(database_path=str(tmp_path / "household-auth.sqlite3"),
                        household_tokens={"house-a": "house-a-token-0123456789", "house-b": "house-b-token-0123456789"})
    app = PantryApplication(PantryService(db), db, settings)
    status, _, _ = call_wsgi(app, "/api/v1/items", token="house-a-token-0123456789", household="house-a")
    assert status == 200
    status, payload, _ = call_wsgi(app, "/api/v1/items", token="house-a-token-0123456789", household="house-b")
    assert status == 401 and payload["error"]["code"] == "unauthorized"
