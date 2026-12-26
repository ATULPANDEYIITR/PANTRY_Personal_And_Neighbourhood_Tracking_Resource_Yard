"""expiry_prediction module for PANTRY_Personal_And_Neighbourhood_Tracking_Resource_Yard.

Project purpose: Helps households track pantry supplies, expiry dates and frequently used ingredients, while optionally sharing surplus food with nearby community groups.

This module is an extension point for the domain capability represented by
its filename. Keep business rules here and expose stable functions to the
service layer. Validate inputs at module boundaries.
"""
from __future__ import annotations

def validate_payload(payload: dict) -> dict:
    """Return a defensive copy of a non-empty mapping."""
    if not isinstance(payload, dict) or not payload:
        raise ValueError("payload must be a non-empty dictionary")
    return dict(payload)

def health_check() -> dict:
    """Return a minimal status response."""
    return {"module": "expiry_prediction", "status": "ok"}
