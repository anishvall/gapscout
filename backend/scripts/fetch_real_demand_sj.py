#!/usr/bin/env python3
"""Refresh the San Jose real-demand snapshot from free, commercially permissible sources.

Usage:
    cd backend
    PYTHONPATH=. python scripts/fetch_real_demand_sj.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.demand.licenses import SOURCE_LICENSES  # noqa: E402
from app.demand.open_gov import (  # noqa: E402
    SJ_311_DATASET,
    SJ_311_RESOURCE_2026,
    SJ_PERMITS_DATASET,
    SJ_PERMITS_RESOURCE,
    aggregate_311,
    aggregate_permits,
    documented_csv_url,
    fetch_acs_household_context,
    fetch_bfs_california,
    fetch_bfs_santa_clara_county,
    fetch_dataset_page,
    fetch_sj_csv,
)
from app.demand.overture_websites import fetch_overture_websites, load_san_jose_places  # noqa: E402
from app.demand.snapshot import SNAPSHOT_DIR, SNAPSHOT_FILE  # noqa: E402
from app.demand.website_audit import audit_sample, select_audit_sample  # noqa: E402
from app.demand.http import http_get  # noqa: E402


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def main() -> int:
    retrieved_at = utcnow_iso()
    print("fetch: robots and San Jose dataset pages", flush=True)
    robots_status, _ctype, robots_body = http_get("https://data.sanjoseca.gov/robots.txt", timeout=20)
    sj_robots = robots_body.decode("utf-8", errors="replace")

    page_311 = fetch_dataset_page(SJ_311_DATASET)
    page_permits = fetch_dataset_page(SJ_PERMITS_DATASET)
    print("fetch: San Jose 311 and permits CSVs", flush=True)
    csv_311 = fetch_sj_csv(SJ_311_RESOURCE_2026)
    csv_permits = fetch_sj_csv(SJ_PERMITS_RESOURCE)
    civic = aggregate_311(csv_311["rows"], retrieved_at=csv_311["retrieved_at"], source_url=csv_311["url"])
    permits = aggregate_permits(csv_permits["rows"], retrieved_at=csv_permits["retrieved_at"], source_url=csv_permits["url"])
    print("fetch: ACS household context and BFS", flush=True)
    acs = fetch_acs_household_context()
    bfs_ca = fetch_bfs_california()
    bfs_county = fetch_bfs_santa_clara_county()

    print("fetch: Overture website URLs for San Jose snapshot IDs", flush=True)
    places = load_san_jose_places()
    website_lookup = fetch_overture_websites([p["overture_id"] for p in places if p.get("overture_id")])
    enriched = []
    for place in places:
        url = website_lookup["websites"].get(place.get("overture_id"))
        if not url:
            continue
        enriched.append({**place, "website": url})
    sample = select_audit_sample(enriched, per_industry=5, limit=50)
    print(f"fetch: auditing {len(sample)} public homepages", flush=True)
    audits = audit_sample(sample)
    reachable = sum(1 for row in audits if row.get("reachable"))
    robots_skipped = sum(1 for row in audits if row.get("skip_reason") == "robots_disallowed")
    booking_published = sum(1 for row in audits if (row.get("online_booking") or {}).get("status") == "published")
    hours_published = sum(1 for row in audits if (row.get("opening_hours") or {}).get("status") == "published")

    snapshot = {
        "dataset": {
            "name": "San Jose real-public demand and service-availability snapshot",
            "dataset_kind": "real_demand_snapshot",
            "snapshot_id": f"san-jose-real-demand-{retrieved_at}",
            "data_origin": "real_public",
            "commercial_rights": True,
            "is_synthetic": False,
            "city": "San Jose",
            "state": "CA",
            "retrieved_at": retrieved_at,
            "license": "Mixed public sources: San Jose CC0, Census public domain, Overture CDLA-Permissive-2.0/Apache-2.0, factual public homepage observations.",
            "attribution": (
                "City of San Jose Open Data (CC0); U.S. Census Bureau ACS and Business Formation Statistics "
                "(not endorsed by the Census Bureau); Overture Maps Places; public business homepages after robots.txt checks."
            ),
            "cost_usd": 0.0,
            "path": "backend/data/real_demand/san_jose_real_demand.json",
        },
        "robots": {
            "sanjose_open_data": {
                "url": "https://data.sanjoseca.gov/robots.txt",
                "http_status": robots_status,
                "body": sj_robots,
                "note": (
                    "robots.txt disallows generic /api/ crawling. The portal developer documentation publishes "
                    "the specific CSV download URL used here for licensed public files. Only those documented "
                    "file downloads were requested."
                ),
            }
        },
        "sources": [
            {
                **SOURCE_LICENSES["sanjose_311"],
                "source_url": csv_311["url"],
                "dataset_page": SJ_311_DATASET,
                "dataset_page_status": page_311["http_status"],
                "retrieved_at": csv_311["retrieved_at"],
                "row_count": csv_311["row_count"],
                "release": "2026 Service Requests CSV, daily update",
            },
            {
                **SOURCE_LICENSES["sanjose_building_permits"],
                "source_url": csv_permits["url"],
                "dataset_page": SJ_PERMITS_DATASET,
                "dataset_page_status": page_permits["http_status"],
                "retrieved_at": csv_permits["retrieved_at"],
                "row_count": csv_permits["row_count"],
                "release": "Active Building Permits CSV, daily update",
            },
            {
                **SOURCE_LICENSES["census_acs"],
                "source_urls": acs["source_urls"],
                "retrieved_at": acs["retrieved_at"],
                "release": acs["vintage"],
            },
            {
                **SOURCE_LICENSES["census_bfs"],
                "source_url": bfs_ca["source_url"],
                "retrieved_at": bfs_ca["retrieved_at"],
                "row_count": bfs_ca["row_count"],
                "county_source_url": bfs_county.get("source_url"),
                "county_available": bfs_county.get("available"),
            },
            {
                **SOURCE_LICENSES["overture_websites"],
                "source_url": website_lookup["source_url"],
                "release": website_lookup["release"],
                "matched_with_website": website_lookup["matched_with_website"],
            },
            {
                **SOURCE_LICENSES["public_website_audit"],
                "retrieved_at": retrieved_at,
                "audited": len(audits),
            },
        ],
        "civic_311": civic,
        "building_permits": permits,
        "acs_household_context": acs,
        "bfs_california": bfs_ca,
        "bfs_santa_clara_county": bfs_county,
        "overture_websites": {
            "release": website_lookup["release"],
            "source_url": website_lookup["source_url"],
            "san_jose_snapshot_places": len(places),
            "matched_with_website": website_lookup["matched_with_website"],
            "sample_size": len(sample),
        },
        "website_audits": audits,
        "website_audit_summary": {
            "audited": len(audits),
            "reachable": reachable,
            "robots_disallowed": robots_skipped,
            "booking_published": booking_published,
            "hours_published": hours_published,
            "limitation": "Homepage observations only. Missing attributes are unavailable. No bot-wall bypass.",
        },
        "excluded_sources": [
            {
                "source": "Santa Clara County DEH food facility inspections",
                "url": "https://data.sccgov.org/resource/2u2d-8jej.json",
                "reason": "Live API returned records, but the dataset license is unspecified. Not ingested into the commercial snapshot.",
            }
        ],
        "intake_templates": {
            "survey": "backend/data/templates/first_party_survey_template.json",
            "authorized_reviews": "backend/data/templates/authorized_review_export_template.json",
            "note": "Templates are not mixed into this snapshot or San Jose demand counts.",
        },
    }
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_FILE.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    summary = {
        "wrote": str(SNAPSHOT_FILE),
        "retrieved_at": retrieved_at,
        "sj_311_rows": csv_311["row_count"],
        "sj_permit_rows": csv_permits["row_count"],
        "acs_households": acs.get("households"),
        "bfs_ca_rows": bfs_ca.get("row_count"),
        "bfs_county_available": bfs_county.get("available"),
        "overture_sj_places": len(places),
        "overture_with_website": website_lookup["matched_with_website"],
        "websites_audited": len(audits),
        "websites_reachable": reachable,
        "robots_disallowed": robots_skipped,
        "cost_usd": 0.0,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
