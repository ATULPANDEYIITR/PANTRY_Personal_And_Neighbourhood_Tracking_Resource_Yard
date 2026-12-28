"""Runtime configuration loaded from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    database_path: str = "data/pantry.sqlite3"
    environment: str = "development"
    api_token: str | None = None
    max_request_bytes: int = 1_048_576
    host: str = "127.0.0.1"
    port: int = 8000

    @classmethod
    def from_environment(cls) -> "Settings":
        environment = os.getenv("PANTRY_ENV", "development").strip().lower()
        token = os.getenv("PANTRY_API_TOKEN") or None
        if environment == "production" and not token:
            raise ValueError("PANTRY_API_TOKEN is required when PANTRY_ENV=production")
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
            max_request_bytes=max_bytes,
            host=os.getenv("PANTRY_HOST", "127.0.0.1"),
            port=port,
        )
