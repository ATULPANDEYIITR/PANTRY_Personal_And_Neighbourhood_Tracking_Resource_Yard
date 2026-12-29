"""Dependency-free JSON WSGI API with bounded requests and consistent errors."""
from __future__ import annotations

import json
import logging
from http import HTTPStatus
from urllib.parse import parse_qs
from typing import Any, Callable

from .config import Settings
from .database import Database
from .receipt_import import parse_receipt
from .security import valid_bearer_token
from .service import ConflictError, NotFoundError, PantryService
from .web_ui import load_web_asset

logger = logging.getLogger("pantry.api")


class PantryApplication:
    def __init__(self, service: PantryService, database: Database, settings: Settings):
        if settings.environment == "production" and not settings.api_token and not settings.household_tokens:
            raise ValueError("production API requires PANTRY_API_TOKEN or household-scoped tokens")
        if settings.api_token is not None and len(settings.api_token) < 16:
            raise ValueError("PANTRY_API_TOKEN must contain at least 16 characters")
        if settings.household_tokens is not None and any(
            not isinstance(household, str) or not household.strip()
            or not isinstance(token, str) or len(token) < 16
            for household, token in settings.household_tokens.items()
        ):
            raise ValueError("household tokens require non-empty household IDs and tokens of at least 16 characters")
        self.service = service
        self.database = database
        self.settings = settings

    def _response(self, start_response: Callable, status: int, payload: dict[str, Any]) -> list[bytes]:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        phrase = HTTPStatus(status).phrase
        start_response(f"{status} {phrase}", [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ])
        return [body]

    def _read_json(self, environ: dict[str, Any]) -> Any:
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if length < 0 or length > self.settings.max_request_bytes:
            raise OverflowError("request body exceeds configured size limit")
        if length == 0:
            return {}
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            raise TypeError("Content-Type must be application/json")
        body = environ["wsgi.input"].read(length)
        if len(body) != length:
            raise ValueError("request body ended before Content-Length bytes were read")
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("request body must contain valid UTF-8 JSON") from exc

    def _read_object(self, environ: dict[str, Any]) -> dict[str, Any]:
        payload = self._read_json(environ)
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
        return payload

    @staticmethod
    def _public_share_listing(listing: dict[str, Any]) -> dict[str, Any]:
        """Strip internal household, inventory, and private note fields from API responses."""
        allowed = ("id", "item_name", "quantity", "unit", "pickup_area", "status", "created_at")
        return {field: listing[field] for field in allowed if field in listing}

    def _household(self, environ: dict[str, Any]) -> str:
        value = environ.get("HTTP_X_HOUSEHOLD_ID", "")
        if not value.strip():
            raise ValueError("X-Household-ID header is required")
        return value.strip()

    def __call__(self, environ: dict[str, Any], start_response: Callable) -> list[bytes]:
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        if method == "GET":
            asset = load_web_asset(path)
            if asset is not None:
                body, content_type = asset
                headers = [
                    ("Content-Type", content_type),
                    ("Content-Length", str(len(body))),
                    ("Cache-Control", "no-cache"),
                    ("X-Content-Type-Options", "nosniff"),
                    ("X-Frame-Options", "DENY"),
                    ("Referrer-Policy", "no-referrer"),
                    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
                    ("Content-Security-Policy",
                     "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                     "connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"),
                ]
                if path == "/sw.js":
                    headers.append(("Service-Worker-Allowed", "/"))
                start_response("200 OK", headers)
                return [body]

        if method == "GET" and path == "/health":
            try:
                return self._response(start_response, 200, {"status": "ok", **self.database.health()})
            except Exception:
                logger.exception("health check failed")
                return self._response(start_response, 503, {"error": {"code": "unhealthy", "message": "service is unavailable"}})

        raw_household_id = environ.get("HTTP_X_HOUSEHOLD_ID", "").strip()
        authorization = environ.get("HTTP_AUTHORIZATION")
        global_access = valid_bearer_token(authorization, self.settings.api_token)
        household_access = valid_bearer_token(
            authorization, (self.settings.household_tokens or {}).get(raw_household_id)
        ) if raw_household_id else False
        feed_access = bool(self.settings.household_tokens) and any(
            valid_bearer_token(authorization, token) for token in self.settings.household_tokens.values()
        )
        auth_configured = bool(self.settings.api_token or self.settings.household_tokens)
        if auth_configured and not (global_access or household_access or (path == "/api/v1/shares" and method == "GET" and feed_access)):
            return self._response(start_response, 401, {"error": {"code": "unauthorized", "message": "valid bearer token for this household required"}})

        try:
            query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=False)
            household_id = None
            if path.startswith("/api/v1/") and not (path == "/api/v1/shares" and method == "GET"):
                household_id = self._household(environ)
            actor_id = f"household:{household_id}" if household_access else "service-admin" if global_access else "local-development"

            if method == "GET" and path == "/api/v1/items":
                return self._response(start_response, 200, {"items": self.service.list_items(
                    household_id, low_stock_only=query.get("low_stock", ["false"])[0].lower() == "true",
                    include_expired=query.get("include_expired", ["true"])[0].lower() == "true",
                    limit=int(query.get("limit", ["100"])[0]), offset=int(query.get("offset", ["0"])[0]))})

            if method == "POST" and path == "/api/v1/items":
                item = self.service.create_item(household_id, self._read_object(environ), actor_id)
                return self._response(start_response, 201, {"item": item})

            if path.startswith("/api/v1/items/"):
                parts = [part for part in path.split("/") if part]
                if len(parts) == 4 and method == "GET":
                    return self._response(start_response, 200, {"item": self.service.get_item(household_id, parts[3])})
                if len(parts) == 5 and parts[4] == "adjustments" and method == "POST":
                    payload = self._read_object(environ)
                    item = self.service.adjust_stock(household_id, parts[3], event_type=payload.get("event_type"),
                                                     quantity=payload.get("quantity"), actor_id=actor_id,
                                                     note=payload.get("note"))
                    return self._response(start_response, 200, {"item": item})

            if method == "GET" and path == "/api/v1/expiry":
                return self._response(start_response, 200, {"items": self.service.expiry_report(
                    household_id, int(query.get("within_days", ["7"])[0]))})

            if method == "GET" and path == "/api/v1/analytics":
                return self._response(start_response, 200, self.service.analytics(
                    household_id, period_days=int(query.get("period_days", ["30"])[0])))

            if method == "GET" and path == "/api/v1/audit/verify":
                return self._response(start_response, 200, self.service.verify_audit_chain(household_id))

            if method == "GET" and path == "/api/v1/audit":
                return self._response(start_response, 200, {"events": self.service.audit_events(
                    household_id, limit=int(query.get("limit", ["100"])[0]))})

            if path == "/api/v1/shares/claimed" and method == "GET":
                return self._response(start_response, 200, {"listings": self.service.list_claimed_share_listings(
                    household_id, limit=int(query.get("limit", ["100"])[0]))})

            if path == "/api/v1/shares/mine" and method == "GET":
                return self._response(start_response, 200, {"listings": self.service.list_household_share_listings(
                    household_id, limit=int(query.get("limit", ["100"])[0]))})

            if path == "/api/v1/shares" and method == "GET":
                return self._response(start_response, 200, {"listings": self.service.list_share_listings(
                    status=query.get("status", ["open"])[0], limit=int(query.get("limit", ["100"])[0]))})
            if path == "/api/v1/shares" and method == "POST":
                payload = self._read_object(environ)
                listing = self.service.create_share_listing(household_id, payload.get("item_id"),
                    quantity=payload.get("quantity"), pickup_area=payload.get("pickup_area"),
                    notes=payload.get("notes"), actor_id=actor_id)
                return self._response(start_response, 201, {"listing": self._public_share_listing(listing)})
            if path.startswith("/api/v1/shares/") and method == "POST":
                parts = [part for part in path.split("/") if part]
                if len(parts) == 5 and parts[4] == "claim":
                    listing = self.service.claim_share_listing(parts[3], household_id, actor_id)
                    return self._response(start_response, 200, {"listing": self._public_share_listing(listing)})
                if len(parts) == 5 and parts[4] == "fulfill":
                    listing = self.service.fulfill_share_listing(parts[3], household_id, actor_id)
                    return self._response(start_response, 200, {"listing": self._public_share_listing(listing)})
                if len(parts) == 5 and parts[4] == "withdraw":
                    listing = self.service.withdraw_share_listing(parts[3], household_id, actor_id)
                    return self._response(start_response, 200, {"listing": self._public_share_listing(listing)})

            if path in {"/api/v1/receipts/preview", "/api/v1/receipts/import"} and method == "POST":
                payload = self._read_object(environ)
                parsed = parse_receipt(payload.get("content"), payload.get("format", "json"))
                if path.endswith("/preview"):
                    return self._response(start_response, 200, {"items": parsed, "count": len(parsed), "committed": False})
                items = self.service.create_items(household_id, parsed, actor_id)
                return self._response(start_response, 201, {"items": items, "count": len(items), "committed": True})

            return self._response(start_response, 404, {"error": {"code": "not_found", "message": "route not found"}})
        except NotFoundError as exc:
            return self._response(start_response, 404, {"error": {"code": "not_found", "message": str(exc)}})
        except ConflictError as exc:
            return self._response(start_response, 409, {"error": {"code": "conflict", "message": str(exc)}})
        except OverflowError as exc:
            return self._response(start_response, 413, {"error": {"code": "payload_too_large", "message": str(exc)}})
        except TypeError as exc:
            return self._response(start_response, 415, {"error": {"code": "unsupported_media_type", "message": str(exc)}})
        except (ValueError, KeyError) as exc:
            return self._response(start_response, 400, {"error": {"code": "invalid_request", "message": str(exc)}})
        except Exception:
            logger.exception("unhandled API error")
            return self._response(start_response, 500, {"error": {"code": "internal_error", "message": "an unexpected error occurred"}})
