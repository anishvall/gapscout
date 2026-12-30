"""Parsers for authorized CSV, JSON, spreadsheet, and platform export files."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from app.demand.mapping import apply_mapping, suggest_mapping


class ParseError(ValueError):
    pass


def inspect_bytes(raw: bytes, filename: str) -> dict[str, Any]:
    rows = parse_bytes(raw, filename)
    columns = sorted({key for row in rows for key in row.keys()})
    return {
        "filename": filename,
        "row_count": len(rows),
        "columns": columns,
        "suggested_mapping": suggest_mapping(columns),
        "preview": rows[:5],
    }


def parse_bytes(raw: bytes, filename: str) -> list[dict[str, Any]]:
    name = (filename or "").lower()
    if name.endswith(".json"):
        return parse_json_bytes(raw)
    if name.endswith(".csv"):
        return parse_csv_bytes(raw)
    if name.endswith(".xlsx"):
        return parse_xlsx_bytes(raw)
    if name.endswith(".xls"):
        return parse_xls_bytes(raw)
    raise ParseError("Supported upload types are CSV, JSON, XLSX, and XLS.")


def parse_csv_bytes(raw: bytes) -> list[dict[str, Any]]:
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def parse_json_bytes(raw: bytes) -> list[dict[str, Any]]:
    payload = json.loads(raw.decode("utf-8"))
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        if isinstance(payload.get("reviews"), list):
            reviews = [row for row in payload["reviews"] if isinstance(row, dict)]
            if _looks_like_gbp_reviews(reviews):
                return _flatten_gbp_reviews(reviews)
            return reviews
        for key in ("records", "data", "items", "feedback", "responses"):
            if isinstance(payload.get(key), list):
                return [row for row in payload[key] if isinstance(row, dict)]
        if payload.get("comment") or payload.get("starRating") or payload.get("reviewer"):
            return _flatten_gbp_reviews([payload])
    raise ParseError("JSON upload must be an array or an object with a records/reviews list.")


def parse_xlsx_bytes(raw: bytes) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(cell).strip() if cell is not None else f"column_{idx}" for idx, cell in enumerate(rows[0])]
    out = []
    for values in rows[1:]:
        out.append({headers[idx]: values[idx] if idx < len(values) else None for idx in range(len(headers))})
    return out


def parse_xls_bytes(raw: bytes) -> list[dict[str, Any]]:
    import xlrd

    book = xlrd.open_workbook(file_contents=raw)
    sheet = book.sheet_by_index(0)
    if sheet.nrows == 0:
        return []
    headers = [str(sheet.cell_value(0, col)).strip() or f"column_{col}" for col in range(sheet.ncols)]
    out = []
    for row_idx in range(1, sheet.nrows):
        out.append({headers[col]: sheet.cell_value(row_idx, col) for col in range(sheet.ncols)})
    return out


def _looks_like_gbp_reviews(reviews: list[dict[str, Any]]) -> bool:
    for row in reviews[:5]:
        if row.get("starRating") or row.get("reviewId"):
            return True
    return False


def _flatten_gbp_reviews(reviews: list[Any]) -> list[dict[str, Any]]:
    out = []
    for row in reviews:
        if not isinstance(row, dict):
            continue
        reviewer = row.get("reviewer") if isinstance(row.get("reviewer"), dict) else {}
        flattened = dict(row)
        flattened.update(
            {
                "external_id": row.get("reviewId") or row.get("review_id") or row.get("external_id"),
                "text": row.get("comment") or row.get("text") or row.get("review_text"),
                "rating": row.get("starRating") or row.get("rating"),
                "date": row.get("createTime") or row.get("updateTime") or row.get("date"),
                "reviewer_name": reviewer.get("displayName") or row.get("reviewer_name"),
                "source_platform": row.get("source_platform") or "google_business_profile_takeout",
                "business_name": row.get("business_name"),
                "city": row.get("city"),
                "raw": row,
            }
        )
        out.append(flattened)
    return out


def map_rows(rows: list[dict[str, Any]], mapping: dict[str, str | None] | None = None) -> list[dict[str, Any]]:
    columns = sorted({key for row in rows for key in row.keys()})
    resolved = suggest_mapping(columns) if mapping is None else mapping
    return [apply_mapping(row, resolved) for row in rows]
