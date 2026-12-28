"""Strict CSV and JSON receipt parsing; no OCR or external service is assumed."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from .schemas import normalize_item_payload

MAX_RECEIPT_BYTES = 1_000_000
MAX_RECEIPT_ROWS = 500


def parse_receipt_csv(content: str) -> list[dict[str, Any]]:
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_RECEIPT_BYTES:
        raise ValueError("CSV receipt must be text no larger than 1 MB")
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise ValueError("CSV receipt must include a header row")
    if "name" not in reader.fieldnames or "quantity" not in reader.fieldnames:
        raise ValueError("CSV receipt requires name and quantity columns")
    allowed = {"name", "category", "quantity", "unit", "low_stock_threshold", "expires_on", "location", "unit_cost"}
    unknown = set(reader.fieldnames) - allowed
    if unknown:
        raise ValueError(f"unsupported CSV columns: {', '.join(sorted(unknown))}")
    rows = []
    for line_number, row in enumerate(reader, start=2):
        if len(rows) >= MAX_RECEIPT_ROWS:
            raise ValueError("a receipt cannot contain more than 500 rows")
        if not any(value and value.strip() for value in row.values() if isinstance(value, str)):
            continue
        try:
            rows.append(normalize_item_payload(row))
        except ValueError as exc:
            raise ValueError(f"CSV row {line_number}: {exc}") from exc
    if not rows:
        raise ValueError("CSV receipt contains no item rows")
    return rows


def parse_receipt_json(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict) and set(payload) == {"items"}:
        payload = payload["items"]
    if not isinstance(payload, list) or not payload:
        raise ValueError("JSON receipt must be a non-empty array of items")
    if len(payload) > MAX_RECEIPT_ROWS:
        raise ValueError("a receipt cannot contain more than 500 rows")
    normalized = []
    for index, item in enumerate(payload, start=1):
        try:
            normalized.append(normalize_item_payload(item))
        except ValueError as exc:
            raise ValueError(f"JSON item {index}: {exc}") from exc
    return normalized


def parse_receipt(content: Any, format_name: str) -> list[dict[str, Any]]:
    if format_name == "csv":
        return parse_receipt_csv(content)
    if format_name == "json":
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except json.JSONDecodeError as exc:
                raise ValueError("receipt content is not valid JSON") from exc
        return parse_receipt_json(content)
    raise ValueError("receipt format must be csv or json")
