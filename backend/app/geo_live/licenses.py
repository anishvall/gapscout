"""Verified license and attribution text for live geographic sources.

These statements were checked against the publishers' terms on 2026-12-22.
They are engineering notes, not legal advice.
"""

from __future__ import annotations

DATA_ORIGIN_REAL_PUBLIC = "real_public"
DATA_ORIGIN_SYNTHETIC_DEMO = "synthetic_demo"
DATA_ORIGIN_AUTHORIZED_IMPORT = "authorized_import"

CENSUS_API_NOTICE = (
    "This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau."
)
CENSUS_SOURCE_NOTICE = (
    "This product uses U.S. Census Bureau data and is not endorsed or certified by the Census Bureau."
)
CENSUS_CITATION_NOTE = (
    "Conclusions drawn from analysis of Census Bureau data are the sole responsibility of GapScout."
)

OVERTURE_ATTRIBUTION = (
    "Place locations from Overture Maps Foundation, overturemaps.org, Places theme. "
    "Sources include Meta, Microsoft, and other providers under CDLA-Permissive-2.0, "
    "and Foursquare under Apache-2.0. Places contains no OpenStreetMap data."
)
OVERTURE_FOURSQUARE_NOTICE = (
    "Data from Foursquare. Copyright 2024 Foursquare Labs, Inc. All rights reserved. "
    "Available under Apache 2.0. Foursquare data was transformed to the Overture schema."
)

TIGER_ATTRIBUTION = (
    "Boundary data from U.S. Census Bureau TIGER/Line and TIGERweb. "
    "TIGER/Line is a registered trademark of the U.S. Census Bureau. "
    "Boundaries are for statistical tabulation and are not legal land descriptions."
)

SOURCE_LICENSES: dict[str, dict[str, str]] = {
    "census_acs": {
        "source_name": "U.S. Census Bureau American Community Survey 5-year estimates",
        "license": "U.S. Government work / public domain (17 U.S.C. §105); Census Bureau citation and non-endorsement rules apply",
        "license_url": "https://www.census.gov/data/developers/about/terms-of-service.html",
        "attribution_text": f"{CENSUS_SOURCE_NOTICE} {CENSUS_CITATION_NOTE}",
        "commercial_use": "allowed_with_attribution",
    },
    "census_cbp": {
        "source_name": "U.S. Census Bureau County Business Patterns",
        "license": "U.S. Government work / public domain (17 U.S.C. §105); Census Bureau citation and non-endorsement rules apply",
        "license_url": "https://www.census.gov/programs-surveys/cbp/data.html",
        "attribution_text": f"{CENSUS_SOURCE_NOTICE} {CENSUS_CITATION_NOTE}",
        "commercial_use": "allowed_with_attribution",
    },
    "census_zbp": {
        "source_name": "U.S. Census Bureau ZIP Code Business Patterns",
        "license": "U.S. Government work / public domain (17 U.S.C. §105); Census Bureau citation and non-endorsement rules apply",
        "license_url": "https://www.census.gov/programs-surveys/cbp/data.html",
        "attribution_text": f"{CENSUS_SOURCE_NOTICE} {CENSUS_CITATION_NOTE}",
        "commercial_use": "allowed_with_attribution",
    },
    "census_tiger": {
        "source_name": "U.S. Census Bureau TIGERweb / Gazetteer place and ZCTA boundaries",
        "license": "CC0 1.0 / U.S. Government work; acknowledgement requested; TIGER/Line is a registered trademark",
        "license_url": "https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html",
        "attribution_text": TIGER_ATTRIBUTION,
        "commercial_use": "allowed_with_attribution",
    },
    "overture_places": {
        "source_name": "Overture Maps Places",
        "license": "CDLA-Permissive-2.0 and Apache-2.0 (no OSM share-alike)",
        "license_url": "https://docs.overturemaps.org/attribution/",
        "attribution_text": f"{OVERTURE_ATTRIBUTION} {OVERTURE_FOURSQUARE_NOTICE}",
        "commercial_use": "allowed_with_attribution",
    },
}


def attribution_footer() -> list[str]:
    return [
        CENSUS_SOURCE_NOTICE,
        "Census figures in the cached snapshot were retrieved from Census Bureau bulk summary files and TIGERweb, not from a paid API.",
        TIGER_ATTRIBUTION,
        OVERTURE_ATTRIBUTION,
        OVERTURE_FOURSQUARE_NOTICE,
        "Geographic metrics are real public statistics and locations. They are not consumer reviews.",
    ]
