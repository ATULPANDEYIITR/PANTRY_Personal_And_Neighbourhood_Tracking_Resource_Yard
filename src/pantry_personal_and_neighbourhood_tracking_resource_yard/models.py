"""Typed domain records returned by the PANTRY application services."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass
class ProjectRecord:
    """Backward-compatible generic record used by the original scaffold API."""
    data: dict[str, Any]
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if not isinstance(self.data, dict) or not self.data:
            raise ValueError("data must be a non-empty dictionary")


@dataclass(frozen=True)
class PantryItem:
    id: str
    household_id: str
    name: str
    category: str | None
    quantity: float
    unit: str
    low_stock_threshold: float
    expires_on: str | None
    location: str | None
    unit_cost: float
    version: int
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: Any) -> "PantryItem":
        return cls(**{key: row[key] for key in cls.__dataclass_fields__})

    def as_dict(self) -> dict[str, Any]:
        return {key: getattr(self, key) for key in self.__dataclass_fields__}
