"""Automated tests for PANTRY_Personal_And_Neighbourhood_Tracking_Resource_Yard."""
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import ProjectService

def test_service_creates_and_retrieves_records():
    service = ProjectService()
    record = service.create({"name": "sample"})
    assert service.get(record["id"])["name"] == "sample"

def test_service_rejects_empty_payload():
    service = ProjectService()
    try:
        service.create({})
    except ValueError:
        pass
    else:
        raise AssertionError("Empty payload must be rejected")
