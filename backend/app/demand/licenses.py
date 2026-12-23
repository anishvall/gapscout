"""Licenses and attribution for Phase 2B real-demand sources."""

from __future__ import annotations

DATA_ORIGIN_REAL_PUBLIC = "real_public"
DATA_ORIGIN_AUTHORIZED = "authorized_import"

CENSUS_ATTRIBUTION = (
    "This product uses U.S. Census Bureau data and is not endorsed or certified by the Census Bureau. "
    "Conclusions drawn from analysis of Census Bureau data are the sole responsibility of GapScout."
)

SJ_OPEN_DATA_ATTRIBUTION = (
    "City of San Jose Open Data Portal, data.sanjoseca.gov. Dataset license CC0 1.0. "
    "Not an official City endorsement of GapScout findings."
)

OVERTURE_ATTRIBUTION = (
    "Place locations and published website URLs from Overture Maps Foundation Places. "
    "CDLA-Permissive-2.0 / Apache-2.0. Places contains no OpenStreetMap data."
)

SOURCE_LICENSES = {
    "sanjose_311": {
        "source_id": "sanjose_311",
        "source_name": "City of San Jose 311 Service Request Data",
        "license": "CC0 1.0 Universal (CC0 1.0) Public Domain Dedication",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution_text": SJ_OPEN_DATA_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "civic_service_request",
    },
    "sanjose_building_permits": {
        "source_id": "sanjose_building_permits",
        "source_name": "City of San Jose Active Building Permits",
        "license": "CC0 1.0 Universal (CC0 1.0) Public Domain Dedication",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution_text": SJ_OPEN_DATA_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "public_permit_activity",
    },
    "census_acs": {
        "source_id": "census_acs",
        "source_name": "U.S. Census Bureau American Community Survey 5-year estimates",
        "license": "U.S. Government work / public domain (17 U.S.C. 105); Census citation and non-endorsement rules apply",
        "license_url": "https://www.census.gov/data/developers/about/terms-of-service.html",
        "attribution_text": CENSUS_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "acs_household_demand_context",
    },
    "census_bfs": {
        "source_id": "census_bfs",
        "source_name": "U.S. Census Bureau Business Formation Statistics",
        "license": "U.S. Government work / public domain (17 U.S.C. 105); Census citation and non-endorsement rules apply",
        "license_url": "https://www.census.gov/econ/bfs/about_the_data.html",
        "attribution_text": CENSUS_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "business_formation_activity",
    },
    "overture_websites": {
        "source_id": "overture_websites",
        "source_name": "Overture Maps Places website URLs",
        "license": "CDLA-Permissive-2.0 and Apache-2.0 (no OSM share-alike)",
        "license_url": "https://docs.overturemaps.org/attribution/",
        "attribution_text": OVERTURE_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "public_place_website",
    },
    "public_website_audit": {
        "source_id": "public_website_audit",
        "source_name": "Public business homepage service-availability audit",
        "license": "Factual observations from publicly reachable pages after robots.txt checks. Page copyright remains with the site owner.",
        "license_url": None,
        "attribution_text": "Homepage URL, retrieval timestamp, robots.txt outcome, and extracted public attributes only.",
        "commercial_use": "factual_public_observation",
        "commercial_rights": True,
        "data_origin": DATA_ORIGIN_REAL_PUBLIC,
        "evidence_class": "public_service_availability",
    },
}


def license_block(source_id: str) -> dict:
    return dict(SOURCE_LICENSES[source_id])
