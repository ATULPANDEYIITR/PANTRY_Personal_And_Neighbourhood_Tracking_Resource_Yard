import pytest

from pantry_personal_and_neighbourhood_tracking_resource_yard.receipt_import import parse_receipt


def test_parse_csv_receipt_normalizes_rows():
    rows = parse_receipt("name,quantity,unit,unit_cost\nRice,2,kg,60\n", "csv")
    assert rows == [{"name": "Rice", "category": None, "quantity": 2.0, "unit": "kg",
                     "low_stock_threshold": 0.0, "expires_on": None, "location": None, "unit_cost": 60.0}]


def test_receipt_parser_rejects_unexpected_columns():
    with pytest.raises(ValueError, match="unsupported CSV columns"):
        parse_receipt("name,quantity,password\nRice,2,secret\n", "csv")


def test_receipt_parser_rejects_partial_invalid_batch():
    with pytest.raises(ValueError, match="JSON item 2"):
        parse_receipt([{"name": "Rice", "quantity": 2}, {"name": "Oil", "quantity": -3}], "json")
