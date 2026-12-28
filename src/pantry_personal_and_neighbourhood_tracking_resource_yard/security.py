"""Constant-time bearer-token checks for the HTTP application."""
from __future__ import annotations

import hmac


def valid_bearer_token(authorization: str | None, expected_token: str | None) -> bool:
    if not expected_token or not authorization or not authorization.startswith("Bearer "):
        return False
    supplied = authorization[7:].strip()
    return bool(supplied) and hmac.compare_digest(supplied.encode("utf-8"), expected_token.encode("utf-8"))
