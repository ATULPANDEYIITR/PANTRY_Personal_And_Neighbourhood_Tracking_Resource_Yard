from __future__ import annotations

import pytest

from pantry_personal_and_neighbourhood_tracking_resource_yard.database import Database
from pantry_personal_and_neighbourhood_tracking_resource_yard.service import PantryService


@pytest.fixture
def service(tmp_path):
    database = Database(str(tmp_path / "pantry-test.sqlite3"))
    return PantryService(database)
