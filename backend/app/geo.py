"""Geographic catalog and normalization for the Bay Area test market.

Designed so additional metros can be added as catalog rows without changing
the analysis pipeline.
"""

from __future__ import annotations

import math
import re
from typing import Any

CITIES: dict[str, dict[str, Any]] = {
    "San Jose": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.3382,
        "lng": -121.8863,
        "zips": ["95110", "95112", "95113", "95116", "95125", "95126", "95128", "95129", "95136"],
        "aliases": ["san jose", "sj", "san josé"],
    },
    "Campbell": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.2872,
        "lng": -121.9500,
        "zips": ["95008", "95009"],
        "aliases": ["campbell"],
    },
    "Los Gatos": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.2358,
        "lng": -121.9624,
        "zips": ["95030", "95031", "95032"],
        "aliases": ["los gatos", "lg"],
    },
    "Cupertino": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.3230,
        "lng": -122.0322,
        "zips": ["95014", "95015"],
        "aliases": ["cupertino"],
    },
    "Santa Clara": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.3541,
        "lng": -121.9552,
        "zips": ["95050", "95051", "95054"],
        "aliases": ["santa clara"],
    },
    "Saratoga": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.2638,
        "lng": -122.0230,
        "zips": ["95070", "95071"],
        "aliases": ["saratoga"],
    },
    "Sunnyvale": {
        "county": "Santa Clara",
        "state": "CA",
        "lat": 37.3688,
        "lng": -122.0363,
        "zips": ["94085", "94086", "94087", "94089"],
        "aliases": ["sunnyvale"],
    },
    "Santa Cruz": {
        "county": "Santa Cruz",
        "state": "CA",
        "lat": 36.9741,
        "lng": -122.0308,
        "zips": ["95060", "95062", "95064", "95065"],
        "aliases": ["santa cruz"],
    },
}

INDUSTRIES: dict[str, dict[str, Any]] = {
    "ice_cream_dessert": {
        "label": "Ice cream & dessert shops",
        "keywords": ["ice cream", "dessert", "gelato", "froyo", "frozen yogurt", "boba dessert", "late-night dessert"],
        "startup_cost_low": 80000,
        "startup_cost_high": 250000,
        "typical_employees": 6,
        "owner_earnings_low": 60000,
        "owner_earnings_high": 160000,
        "capital_intensity": 0.45,
    },
    "coffee_shops": {
        "label": "Coffee shops",
        "keywords": ["coffee", "cafe", "espresso", "latte", "coffee shop"],
        "startup_cost_low": 120000,
        "startup_cost_high": 400000,
        "typical_employees": 8,
        "owner_earnings_low": 50000,
        "owner_earnings_high": 140000,
        "capital_intensity": 0.55,
    },
    "automotive_repair": {
        "label": "Automotive repair",
        "keywords": ["auto repair", "mechanic", "car repair", "automotive", "oil change", "brake"],
        "startup_cost_low": 150000,
        "startup_cost_high": 500000,
        "typical_employees": 7,
        "owner_earnings_low": 80000,
        "owner_earnings_high": 180000,
        "capital_intensity": 0.7,
    },
    "mobile_detailing": {
        "label": "Mobile detailing",
        "keywords": ["detailing", "car wash", "mobile detail", "auto detailing"],
        "startup_cost_low": 15000,
        "startup_cost_high": 60000,
        "typical_employees": 3,
        "owner_earnings_low": 50000,
        "owner_earnings_high": 120000,
        "capital_intensity": 0.2,
    },
    "gyms_fitness": {
        "label": "Gyms & fitness centers",
        "keywords": ["gym", "fitness", "workout", "crossfit", "yoga studio", "personal training"],
        "startup_cost_low": 100000,
        "startup_cost_high": 600000,
        "typical_employees": 10,
        "owner_earnings_low": 70000,
        "owner_earnings_high": 170000,
        "capital_intensity": 0.65,
    },
    "home_services": {
        "label": "Home services",
        "keywords": ["plumber", "electrician", "hvac", "handyman", "home repair", "contractor"],
        "startup_cost_low": 25000,
        "startup_cost_high": 120000,
        "typical_employees": 5,
        "owner_earnings_low": 80000,
        "owner_earnings_high": 200000,
        "capital_intensity": 0.3,
    },
    "pet_grooming": {
        "label": "Pet grooming",
        "keywords": ["pet grooming", "dog groomer", "groomer", "pet salon"],
        "startup_cost_low": 40000,
        "startup_cost_high": 150000,
        "typical_employees": 4,
        "owner_earnings_low": 45000,
        "owner_earnings_high": 110000,
        "capital_intensity": 0.35,
    },
    "restaurants": {
        "label": "Restaurants",
        "keywords": ["restaurant", "dining", "dinner", "brunch", "bistro"],
        "startup_cost_low": 200000,
        "startup_cost_high": 800000,
        "typical_employees": 15,
        "owner_earnings_low": 50000,
        "owner_earnings_high": 180000,
        "capital_intensity": 0.8,
    },
    "beauty_wellness": {
        "label": "Beauty & wellness services",
        "keywords": ["salon", "spa", "nails", "beauty", "massage", "facial", "barber"],
        "startup_cost_low": 60000,
        "startup_cost_high": 250000,
        "typical_employees": 6,
        "owner_earnings_low": 50000,
        "owner_earnings_high": 140000,
        "capital_intensity": 0.4,
    },
    "residential_cleaning": {
        "label": "Residential cleaning",
        "keywords": ["cleaning", "house cleaning", "maid", "janitorial home", "deep clean"],
        "startup_cost_low": 10000,
        "startup_cost_high": 50000,
        "typical_employees": 4,
        "owner_earnings_low": 45000,
        "owner_earnings_high": 130000,
        "capital_intensity": 0.15,
    },
}

ZIP_TO_CITY: dict[str, str] = {}
for city_name, meta in CITIES.items():
    for z in meta["zips"]:
        ZIP_TO_CITY[z] = city_name

ALIAS_TO_CITY: dict[str, str] = {}
for city_name, meta in CITIES.items():
    ALIAS_TO_CITY[city_name.lower()] = city_name
    for alias in meta["aliases"]:
        ALIAS_TO_CITY[alias] = city_name


def normalize_city(value: str | None) -> str | None:
    if not value:
        return None
    key = re.sub(r"[^a-z\s]", "", value.strip().lower())
    key = re.sub(r"\s+", " ", key).strip()
    return ALIAS_TO_CITY.get(key)


def normalize_zip(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"\D", "", str(value))
    if len(digits) >= 5:
        return digits[:5]
    return None


def city_from_zip(zip_code: str | None) -> str | None:
    z = normalize_zip(zip_code)
    if not z:
        return None
    return ZIP_TO_CITY.get(z)


def haversine_miles(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def city_centroid(city: str) -> tuple[float, float] | None:
    meta = CITIES.get(city)
    if not meta:
        return None
    return meta["lat"], meta["lng"]


def zip_centroid(zip_code: str) -> tuple[float, float] | None:
    city = city_from_zip(zip_code)
    if not city:
        return None
    # Offset ZIP slightly from city centroid using a stable hash so points are distinct.
    lat, lng = CITIES[city]["lat"], CITIES[city]["lng"]
    h = sum(ord(c) for c in zip_code)
    return lat + ((h % 17) - 8) * 0.004, lng + ((h % 13) - 6) * 0.004


def normalize_industry(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip().lower().replace("&", "and").replace("-", " ").replace("_", " ")
    raw = re.sub(r"\s+", " ", raw)
    if raw in {"any", "all", "*"}:
        return "any"
    for slug, meta in INDUSTRIES.items():
        if raw == slug.replace("_", " ") or raw == meta["label"].lower():
            return slug
        for kw in meta["keywords"]:
            if kw in raw or raw in kw:
                return slug
    # slug exact
    slug_try = raw.replace(" ", "_")
    if slug_try in INDUSTRIES:
        return slug_try
    return None


def catalog_payload() -> dict[str, Any]:
    return {
        "cities": [
            {
                "name": name,
                "county": meta["county"],
                "state": meta["state"],
                "lat": meta["lat"],
                "lng": meta["lng"],
                "zips": meta["zips"],
            }
            for name, meta in CITIES.items()
        ],
        "industries": [
            {"slug": slug, "label": meta["label"]} for slug, meta in INDUSTRIES.items()
        ],
        "expansion_ready": True,
        "note": "Catalog currently covers the 8-city Bay Area test market and is structured for nationwide expansion.",
    }
