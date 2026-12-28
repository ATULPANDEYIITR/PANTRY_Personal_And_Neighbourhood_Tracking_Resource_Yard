"""Runtime configuration loaded from environment variables."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: str = "data/pantry.sqlite3"
    environment: str = "development"
    api_token: str | None = None
    household_tokens: dict[str, str] | None = None
    max_request_bytes: int = 1_048_576
    host: str = "127.0.0.1"
    port: int = 8000

    @classmethod
    def from_environment(cls) -> "Settings":
        environment = os.getenv("PANTRY_ENV", "development").strip().lower()
        token = os.getenv("PANTRY_API_TOKEN") or None
        raw_household_tokens = os.getenv("PANTRY_HOUSEHOLD_TOKENS", "")
        try:
            household_tokens = json.loads(raw_household_tokens) if raw_household_tokens else {}
        except json.JSONDecodeError as exc:
            raise ValueError("PANTRY_HOUSEHOLD_TOKENS must be a JSON object") from exc
        if not isinstance(household_tokens, dict) or any(
            not isinstance(key, str) or not key.strip() or not isinstance(value, str) or len(value) < 16
            for key, value in household_tokens.items()
        ):
            raise ValueError("PANTRY_HOUSEHOLD_TOKENS must map household IDs to tokens of at least 16 characters")
        if environment == "production" and not token and not household_tokens:
            raise ValueError("PANTRY_API_TOKEN or PANTRY_HOUSEHOLD_TOKENS is required in production")
        try:
            max_bytes = int(os.getenv("PANTRY_MAX_REQUEST_BYTES", "1048576"))
            port = int(os.getenv("PANTRY_PORT", "8000"))
        except ValueError as exc:
            raise ValueError("PANTRY_MAX_REQUEST_BYTES and PANTRY_PORT must be integers") from exc
        if not 1_024 <= max_bytes <= 10_485_760:
            raise ValueError("PANTRY_MAX_REQUEST_BYTES must be between 1024 and 10485760")
        if not 1 <= port <= 65_535:
            raise ValueError("PANTRY_PORT must be between 1 and 65535")
        database_path = os.getenv("PANTRY_DATABASE_PATH", "data/pantry.sqlite3")
        if database_path != ":memory:":
            Path(database_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        return cls(
            database_path=database_path,
            environment=environment,
            api_token=token,
            household_tokens=household_tokens,
            max_request_bytes=max_bytes,
            host=os.getenv("PANTRY_HOST", "127.0.0.1"),
            port=port,
        )
