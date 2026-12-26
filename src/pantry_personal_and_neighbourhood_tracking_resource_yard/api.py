"""Framework-neutral API boundary for PANTRY_Personal_And_Neighbourhood_Tracking_Resource_Yard."""
from .service import ProjectService

service = ProjectService()

def create_record(payload: dict) -> dict:
    """Create a record and return its public representation."""
    return service.create(payload)

def get_record(record_id: str) -> dict:
    """Retrieve a record by identifier."""
    return service.get(record_id)
