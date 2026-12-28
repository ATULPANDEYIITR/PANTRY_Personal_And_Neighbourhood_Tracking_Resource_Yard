"""Compatibility adapters for inventory item validation and service calls."""
from pantry_personal_and_neighbourhood_tracking_resource_yard.schemas import normalize_item_payload


def validate_payload(payload: dict) -> dict:
    return normalize_item_payload(payload)


def create_item(service, household_id: str, payload: dict, actor_id: str = "app-adapter") -> dict:
    return service.create_item(household_id, validate_payload(payload), actor_id)
