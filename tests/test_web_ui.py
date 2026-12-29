from __future__ import annotations

import io
import json
from pathlib import Path

from pantry_personal_and_neighbourhood_tracking_resource_yard.config import Settings
from pantry_personal_and_neighbourhood_tracking_resource_yard.database import Database
from pantry_personal_and_neighbourhood_tracking_resource_yard.http import PantryApplication
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


def call(app, path: str):
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": path,
        "QUERY_STRING": "",
        "CONTENT_LENGTH": "0",
        "wsgi.input": io.BytesIO(b""),
    }
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(app(environ, start_response))
    return int(captured["status"].split()[0]), captured["headers"], body


def make_app(tmp_path):
    database = Database(str(tmp_path / "web-ui.sqlite3"))
    return PantryApplication(
        PantryService(database),
        database,
        Settings(database_path=str(tmp_path / "web-ui.sqlite3")),
    )


def test_browser_homepage_is_served_with_security_headers(tmp_path, monkeypatch):
    repository_web = Path(__file__).resolve().parents[1] / "web"
    monkeypatch.setenv("PANTRY_WEB_ROOT", str(repository_web))
    app = make_app(tmp_path)

    status, headers, body = call(app, "/")

    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "style-src 'self'" in headers["Content-Security-Policy"]
    assert "'unsafe-inline'" not in headers["Content-Security-Policy"]
    html = body.decode("utf-8")
    assert 'id="page-content"' in html
    assert "/assets/app.js" in html
    assert "/assets/app.css" in html


def test_browser_assets_and_manifest_are_served_from_allow_list(tmp_path, monkeypatch):
    repository_web = Path(__file__).resolve().parents[1] / "web"
    monkeypatch.setenv("PANTRY_WEB_ROOT", str(repository_web))
    app = make_app(tmp_path)

    expected_types = {
        "/assets/app.css": "text/css",
        "/assets/app.js": "text/javascript",
        "/assets/icon.svg": "image/svg+xml",
        "/manifest.webmanifest": "application/manifest+json",
        "/sw.js": "text/javascript",
    }
    for path, content_type in expected_types.items():
        status, headers, body = call(app, path)
        assert status == 200
        assert headers["Content-Type"].startswith(content_type)
        assert body
    status, _, body = call(app, "/manifest.webmanifest")
    manifest = json.loads(body)
    assert status == 200
    assert manifest["short_name"] == "PANTRY"
    status, headers, _ = call(app, "/sw.js")
    assert status == 200
    assert headers["Service-Worker-Allowed"] == "/"


def test_unknown_static_path_does_not_expose_filesystem(tmp_path, monkeypatch):
    repository_web = Path(__file__).resolve().parents[1] / "web"
    monkeypatch.setenv("PANTRY_WEB_ROOT", str(repository_web))
    app = make_app(tmp_path)

    status, headers, body = call(app, "/assets/../../etc/passwd")

    assert status == 404
    assert headers["Content-Type"].startswith("application/json")
    payload = json.loads(body)
    assert payload["error"]["code"] == "not_found"
    assert b"root:" not in body
