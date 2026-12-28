"""Application factories and backward-compatible framework-neutral helpers."""
from __future__ import annotations

from typing import Any

from .config import Settings
from .database import Database
from .http import PantryApplication
from .service import PantryService, ProjectService

_legacy_service = ProjectService()


def create_application(settings: Settings | None = None) -> PantryApplication:
    """Create an isolated WSGI application and its database-backed services."""
    runtime = settings or Settings.from_environment()
    database = Database(runtime.database_path)
    return PantryApplication(PantryService(database), database, runtime)


def create_record(payload: dict[str, Any]) -> dict[str, Any]:
    """Retain the original in-memory API for existing scaffold integrations."""
    return _legacy_service.create(payload)


def get_record(record_id: str) -> dict[str, Any]:
    return _legacy_service.get(record_id)
