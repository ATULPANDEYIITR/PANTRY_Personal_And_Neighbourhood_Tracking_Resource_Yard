"""Compatibility adapter exposing the transactional pantry service."""
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


def add_stock(service: PantryService, household_id: str, item_id: str, quantity: float, actor_id: str = "app-adapter") -> dict:
    return service.adjust_stock(household_id, item_id, event_type="restock", quantity=quantity, actor_id=actor_id)


def consume_stock(service: PantryService, household_id: str, item_id: str, quantity: float, actor_id: str = "app-adapter") -> dict:
    return service.adjust_stock(household_id, item_id, event_type="consume", quantity=quantity, actor_id=actor_id)
