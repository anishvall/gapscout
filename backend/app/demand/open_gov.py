"""Adapter A — San Jose / Census open-government demand and market-activity ingest."""

from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime, timezone
from typing import Any
from xml.etree import ElementTree as ET

from app.demand.http import USER_AGENT, http_get
from app.demand.licenses import license_block
from app.geo_live.metrics import parse_acs_number

SJ_311_DATASET = "https://data.sanjoseca.gov/dataset/311-service-request-data"
SJ_PERMITS_DATASET = "https://data.sanjoseca.gov/dataset/active-building-permits"
SJ_311_RESOURCE_2026 = "01a2587e-7209-7164-924b-85192f0e3488"
SJ_PERMITS_RESOURCE = "01a2587e-740f-77fe-9757-1539fb23a483"
SJ_DOWNLOAD = "https://data.sanjoseca.gov/api/public/catalog/resources/{rid}/download?format=csv"
ACS_YEAR = 2024
ACS_GEO_ID = "1600000US0668000"
BFS_MONTHLY = "https://www.census.gov/econ/bfs/csv/bfs_monthly.csv"
BFS_COUNTY_XLSX = "https://www.census.gov/econ/bfs/xlsx/bfs_county_apps_annual.xlsx"
SANTA_CLARA_FIPS = "06085"


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def documented_csv_url(resource_id: str) -> str:
    return SJ_DOWNLOAD.format(rid=resource_id)


def discover_resource_id(dataset_html: str, year_label: str | None = None) -> str | None:
    ids = re.findall(r"/dataset/[^/]+/resource/(01a2587e-[a-z0-9-]+)", dataset_html)
    if not ids:
        ids = re.findall(r"/api/public/catalog/resources/(01a2587e-[a-z0-9-]+)/download", dataset_html)
    if year_label:
        # Prefer the last matching resource on yearly 311 pages; caller may pass an explicit id.
        pass
    return ids[-1] if ids else None


def _decode(body: bytes) -> str:
    return body.decode("utf-8-sig", errors="replace")


def fetch_sj_csv(resource_id: str, *, timeout: int = 180) -> dict[str, Any]:
    url = documented_csv_url(resource_id)
    retrieved_at = utcnow_iso()
    status, content_type, body = http_get(url, timeout=timeout)
    if status != 200:
        raise RuntimeError(f"San Jose CSV download failed HTTP {status} for {url}")
    text = _decode(body)
    reader = csv.DictReader(io.StringIO(text))
    rows = [dict(row) for row in reader]
    return {
        "url": url,
        "http_status": status,
        "content_type": content_type,
        "retrieved_at": retrieved_at,
        "row_count": len(rows),
        "rows": rows,
        "bytes": len(body),
        "user_agent": USER_AGENT,
    }


def _parse_coord(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def aggregate_311(rows: list[dict[str, Any]], *, retrieved_at: str, source_url: str, sample_size: int = 40) -> dict[str, Any]:
    license_info = license_block("sanjose_311")
    by_type: Counter[str] = Counter()
    by_dept: Counter[str] = Counter()
    by_status: Counter[str] = Counter()
    samples: list[dict[str, Any]] = []
    dated = 0
    with_coords = 0
    for row in rows:
        service = (row.get("Service Type") or row.get("service_type") or "unspecified").strip() or "unspecified"
        dept = (row.get("Department") or "unspecified").strip() or "unspecified"
        status = (row.get("Status") or "unspecified").strip() or "unspecified"
        by_type[service] += 1
        by_dept[dept] += 1
        by_status[status] += 1
        lat = _parse_coord(row.get("Latitude"))
        lng = _parse_coord(row.get("Longitude"))
        if lat is not None and lng is not None:
            with_coords += 1
        if row.get("Date Created"):
            dated += 1
        if len(samples) < sample_size and lat is not None and lng is not None:
            incident = str(row.get("Incident_ID") or row.get("Incident ID") or f"sj311-{len(samples)+1}")
            samples.append(
                {
                    "id": f"sj311-{incident}",
                    "evidence_class": "civic_service_request",
                    "data_origin": "real_public",
                    "commercial_rights": True,
                    "is_customer_review": False,
                    "is_verified_transaction": False,
                    "service_type": service,
                    "department": dept,
                    "status": status,
                    "lat": lat,
                    "lng": lng,
                    "created_at": row.get("Date Created"),
                    "source": "sanjose_311",
                    "source_url": source_url,
                    "license": license_info["license"],
                    "retrieved_at": retrieved_at,
                    "city": "San Jose",
                    "text": f"San Jose 311 civic service request: {service} ({dept}, {status}). Not a customer review.",
                }
            )
    return {
        "source": license_info,
        "source_url": source_url,
        "dataset_page": SJ_311_DATASET,
        "retrieved_at": retrieved_at,
        "row_count": len(rows),
        "dated_count": dated,
        "with_coordinates": with_coords,
        "by_service_type": by_type.most_common(25),
        "by_department": by_dept.most_common(15),
        "by_status": dict(by_status),
        "sample_records": samples,
        "limitation": (
            "311 records are municipal civic service requests. They measure resident reports to city government, "
            "not private-business customer reviews, willingness to pay, or verified transactions."
        ),
    }


def aggregate_permits(rows: list[dict[str, Any]], *, retrieved_at: str, source_url: str) -> dict[str, Any]:
    license_info = license_block("sanjose_building_permits")
    by_type: Counter[str] = Counter()
    by_status: Counter[str] = Counter()
    raw_keys = list(rows[0].keys()) if rows else []
    pii = {"applicant", "ownername", "owner", "contractor", "phone", "email"}
    keys = [k for k in raw_keys if k.lower() not in pii]
    type_key = next((k for k in keys if k.lower() in {"permit type", "permittype", "type", "work type", "worktype"}), None)
    status_key = next((k for k in keys if k.lower() in {"status", "permit status", "permitstatus"}), None)
    for row in rows:
        label = (row.get(type_key) if type_key else None) or "unspecified"
        by_type[str(label).strip() or "unspecified"] += 1
        if status_key:
            by_status[str(row.get(status_key) or "unspecified").strip() or "unspecified"] += 1
    return {
        "source": license_info,
        "source_url": source_url,
        "dataset_page": SJ_PERMITS_DATASET,
        "retrieved_at": retrieved_at,
        "row_count": len(rows),
        "columns": keys,
        "by_permit_type": by_type.most_common(20),
        "by_status": dict(by_status),
        "limitation": (
            "Active building permits measure permitted construction activity, not consumer demand for local services."
        ),
    }


def _acs_url(table: str) -> str:
    return (
        f"https://www2.census.gov/programs-surveys/acs/summary_file/{ACS_YEAR}/"
        f"table-based-SF/data/5YRData/acsdt5y{ACS_YEAR}-{table}.dat"
    )


def fetch_acs_place_row(table: str, geo_id: str = ACS_GEO_ID) -> dict[str, Any]:
    from urllib.request import Request, urlopen

    from app.demand.http import USER_AGENT

    url = _acs_url(table)
    retrieved_at = utcnow_iso()
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=300) as resp:
        status = int(getattr(resp, "status", 200) or 200)
        if status != 200:
            raise RuntimeError(f"ACS download failed HTTP {status} for {url}")
        header = resp.readline().decode("utf-8", errors="replace").strip().split("|")
        for raw in resp:
            line = raw.decode("utf-8", errors="replace").strip()
            if line.startswith(geo_id + "|"):
                values = line.split("|")
                row = dict(zip(header, values))
                return {"url": url, "retrieved_at": retrieved_at, "row": row, "http_status": status}
    raise RuntimeError(f"ACS table {table} did not contain {geo_id}")


def fetch_acs_household_context() -> dict[str, Any]:
    households = fetch_acs_place_row("b11001")
    commute = fetch_acs_place_row("b08301")
    tenure = fetch_acs_place_row("b25003")
    units = fetch_acs_place_row("b25001")
    h = households["row"]
    c = commute["row"]
    t = tenure["row"]
    u = units["row"]
    license_info = license_block("census_acs")
    retrieved_at = max(households["retrieved_at"], commute["retrieved_at"], tenure["retrieved_at"], units["retrieved_at"])
    return {
        "source": license_info,
        "retrieved_at": retrieved_at,
        "vintage": "2020-2024 ACS 5-year",
        "acs_geo_id": ACS_GEO_ID,
        "source_urls": [households["url"], commute["url"], tenure["url"], units["url"]],
        "households": parse_acs_number(h.get("B11001_E001")),
        "households_moe": parse_acs_number(h.get("B11001_M001")),
        "workers_16_plus": parse_acs_number(c.get("B08301_E001")),
        "drove_alone": parse_acs_number(c.get("B08301_E003")),
        "public_transport": parse_acs_number(c.get("B08301_E010")),
        "work_from_home": parse_acs_number(c.get("B08301_E021")),
        "occupied_housing_units": parse_acs_number(t.get("B25003_E001")),
        "owner_occupied": parse_acs_number(t.get("B25003_E002")),
        "renter_occupied": parse_acs_number(t.get("B25003_E003")),
        "housing_units": parse_acs_number(u.get("B25001_E001")),
        "limitation": (
            "ACS household, commute, and tenure figures are population demand-context indicators. "
            "They are not customer reviews or purchasing transactions."
        ),
        "data_origin": "real_public",
        "commercial_rights": True,
        "evidence_class": "acs_household_demand_context",
    }


def fetch_bfs_california() -> dict[str, Any]:
    retrieved_at = utcnow_iso()
    status, _ctype, body = http_get(BFS_MONTHLY, timeout=60)
    if status != 200:
        raise RuntimeError(f"BFS monthly download failed HTTP {status}")
    reader = csv.DictReader(io.StringIO(_decode(body)))
    rows = [row for row in reader if (row.get("geo") or "").strip() == "CA"]
    latest = None
    for row in rows:
        if (row.get("series") or "") == "BA_BA" and (row.get("naics_sector") or "") == "TOTAL" and (row.get("sa") or "") == "U":
            latest = row
    license_info = license_block("census_bfs")
    return {
        "source": license_info,
        "source_url": BFS_MONTHLY,
        "retrieved_at": retrieved_at,
        "geography": "California",
        "geography_note": "Monthly BFS in this file is published for the United States and states, not San Jose city.",
        "row_count": len(rows),
        "latest_unadjusted_total_applications": latest,
        "data_origin": "real_public",
        "commercial_rights": True,
        "evidence_class": "business_formation_activity",
        "limitation": "Business applications measure formation filings, not consumer demand or completed purchases.",
    }


def _xlsx_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    try:
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    except KeyError:
        return []
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    out = []
    for si in root.findall("m:si", ns):
        texts = [t.text or "" for t in si.findall(".//m:t", ns)]
        out.append("".join(texts))
    return out


def fetch_bfs_santa_clara_county() -> dict[str, Any]:
    retrieved_at = utcnow_iso()
    status, _ctype, body = http_get(BFS_COUNTY_XLSX, timeout=60)
    license_info = license_block("census_bfs")
    result: dict[str, Any] = {
        "source": license_info,
        "source_url": BFS_COUNTY_XLSX,
        "retrieved_at": retrieved_at,
        "http_status": status,
        "county_fips": SANTA_CLARA_FIPS,
        "county_name": "Santa Clara County, CA",
        "data_origin": "real_public",
        "commercial_rights": True,
        "evidence_class": "business_formation_activity",
        "available": False,
        "rows": [],
    }
    if status != 200:
        result["limitation"] = f"County BFS workbook returned HTTP {status}."
        return result
    try:
        zf = zipfile.ZipFile(io.BytesIO(body))
        strings = _xlsx_shared_strings(zf)
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        matched = []
        for row in sheet.findall("m:sheetData/m:row", ns):
            values = []
            for cell in row.findall("m:c", ns):
                value = cell.find("m:v", ns)
                raw = value.text if value is not None else ""
                if cell.get("t") == "s" and raw.isdigit():
                    raw = strings[int(raw)]
                values.append(raw)
            joined = " ".join(values)
            if SANTA_CLARA_FIPS in joined or "Santa Clara" in joined:
                matched.append(values)
        result["available"] = bool(matched)
        result["row_count"] = len(matched)
        result["rows"] = matched[:12]
        result["limitation"] = (
            "County business applications are formation filings for Santa Clara County, not San Jose customer reviews."
        )
    except Exception as exc:  # noqa: BLE001
        result["limitation"] = f"County BFS workbook could not be parsed: {exc}"
    return result


def fetch_dataset_page(url: str) -> dict[str, Any]:
    retrieved_at = utcnow_iso()
    status, content_type, body = http_get(url, timeout=30)
    return {
        "url": url,
        "http_status": status,
        "content_type": content_type,
        "retrieved_at": retrieved_at,
        "html": _decode(body),
    }
