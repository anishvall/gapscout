"""Catalog identifiers and industry crosswalks for the Bay Area test market.

The schema is nationwide-ready: each city row carries Census GEOIDs so more
places can be added without changing ingest code.
"""

from __future__ import annotations

from typing import Any

# ACS 5-year place GEO_IDs use summary level 160: 1600000US + state + place.
MARKETS: dict[str, dict[str, Any]] = {
    "San Jose": {
        "state_fips": "06",
        "place_fips": "68000",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0668000",
        "gazetteer_name": "San Jose city",
    },
    "Campbell": {
        "state_fips": "06",
        "place_fips": "10345",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0610345",
        "gazetteer_name": "Campbell city",
    },
    "Los Gatos": {
        "state_fips": "06",
        "place_fips": "44112",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0644112",
        "gazetteer_name": "Los Gatos town",
    },
    "Cupertino": {
        "state_fips": "06",
        "place_fips": "17610",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0617610",
        "gazetteer_name": "Cupertino city",
    },
    "Santa Clara": {
        "state_fips": "06",
        "place_fips": "69084",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0669084",
        "gazetteer_name": "Santa Clara city",
    },
    "Saratoga": {
        "state_fips": "06",
        "place_fips": "70280",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0670280",
        "gazetteer_name": "Saratoga city",
    },
    "Sunnyvale": {
        "state_fips": "06",
        "place_fips": "77000",
        "county_fips": "085",
        "county_name": "Santa Clara",
        "acs_geo_id": "1600000US0677000",
        "gazetteer_name": "Sunnyvale city",
    },
    "Santa Cruz": {
        "state_fips": "06",
        "place_fips": "69112",
        "county_fips": "087",
        "county_name": "Santa Cruz",
        "acs_geo_id": "1600000US0669112",
        "gazetteer_name": "Santa Cruz city",
    },
}

# NAICS 2017 codes used by CBP/ZBP 2023. Coffee and ice cream share 722515.
INDUSTRY_NAICS: dict[str, list[str]] = {
    "ice_cream_dessert": ["722515"],
    "coffee_shops": ["722515"],
    "automotive_repair": ["811111", "811112", "811113", "811118", "811121", "811122", "811191", "811198"],
    "mobile_detailing": ["811192"],
    "gyms_fitness": ["713940"],
    "home_services": ["238210", "238220", "238160", "238170", "238350"],
    "pet_grooming": ["812910"],
    "restaurants": ["722511", "722513", "722514"],
    "beauty_wellness": ["812111", "812112", "812113", "812199"],
    "residential_cleaning": ["561720"],
}

NAICS_NOTES: dict[str, str] = {
    "ice_cream_dessert": "NAICS 722515 also includes coffee and snack bars; CBP/ZBP cannot split dessert from coffee.",
    "coffee_shops": "NAICS 722515 also includes ice cream and snack bars; CBP/ZBP cannot split coffee from dessert.",
    "mobile_detailing": "NAICS 811192 is car washes; mobile detailing is not separately tabulated.",
    "home_services": "NAICS specialty-trade contractors; excludes some handyman sole proprietors without paid employees.",
    "residential_cleaning": "NAICS 561720 is janitorial services and is broader than residential cleaning.",
    "pet_grooming": "NAICS 812910 includes pet care services beyond grooming.",
}

# Overture Places taxonomy / basic_category values observed in the 2026-12-16.0 release.
OVERTURE_CATEGORY_MAP: dict[str, set[str]] = {
    "ice_cream_dessert": {
        "ice_cream_shop",
        "frozen_yogurt_shop",
        "gelato_shop",
        "dessert_shop",
        "shaved_ice_shop",
        "cupcake_shop",
        "donut_shop",
        "bakery",
    },
    "coffee_shops": {"coffee_shop", "cafe", "coffee_roastery"},
    "automotive_repair": {
        "automotive_repair",
        "auto_repair",
        "oil_change_station",
        "tire_shop",
        "brake_shop",
        "transmission_shop",
        "auto_body_shop",
    },
    "mobile_detailing": {"car_wash", "auto_detailing", "car_detailing", "mobile_car_wash"},
    "gyms_fitness": {
        "gym",
        "fitness_center",
        "yoga_studio",
        "pilates_studio",
        "gym_or_fitness_center",
        "boxing_gym",
        "crossfit_gym",
    },
    "home_services": {
        "home_service",
        "plumbing",
        "plumber",
        "electrician",
        "hvac_service",
        "hvac",
        "contractor",
        "handyman",
        "roofing",
        "carpenter",
    },
    "pet_grooming": {"pet_groomer", "pet_grooming", "pet_grooming_service"},
    "restaurants": {
        "restaurant",
        "fast_food_restaurant",
        "casual_eatery",
        "mexican_restaurant",
        "chinese_restaurant",
        "pizza_restaurant",
        "vietnamese_restaurant",
        "indian_restaurant",
        "japanese_restaurant",
        "italian_restaurant",
        "thai_restaurant",
        "american_restaurant",
        "sushi_restaurant",
        "seafood_restaurant",
        "burger_restaurant",
        "sandwich_shop",
    },
    "beauty_wellness": {
        "beauty_salon",
        "hair_salon",
        "nail_salon",
        "barber",
        "spa",
        "massage_therapy",
        "personal_or_beauty_service",
        "wellness_service",
        "day_spa",
    },
    "residential_cleaning": {
        "house_cleaning",
        "cleaning_service",
        "home_cleaning",
        "janitorial_service",
        "carpet_cleaning",
    },
}

# Hierarchy tokens that should not pull a place into restaurants.
RESTAURANT_EXCLUDE = {
    "coffee_shop",
    "cafe",
    "ice_cream_shop",
    "dessert_shop",
    "bakery",
    "bar",
    "nightlife",
}


def map_overture_industry(
    *,
    basic_category: str | None,
    taxonomy_primary: str | None,
    hierarchy: list[str] | None,
) -> str | None:
    tokens = {t for t in [basic_category, taxonomy_primary, *(hierarchy or [])] if t}
    # Prefer more specific food categories before general restaurants.
    for slug in (
        "ice_cream_dessert",
        "coffee_shops",
        "mobile_detailing",
        "automotive_repair",
        "gyms_fitness",
        "pet_grooming",
        "residential_cleaning",
        "beauty_wellness",
        "home_services",
        "restaurants",
    ):
        if tokens & OVERTURE_CATEGORY_MAP[slug]:
            if slug == "restaurants" and tokens & RESTAURANT_EXCLUDE:
                continue
            if slug == "home_services" and "interior_design" in tokens and not (
                tokens & {"plumbing", "plumber", "electrician", "hvac", "hvac_service", "contractor", "handyman"}
            ):
                continue
            return slug
    if "restaurant" in tokens and not (tokens & RESTAURANT_EXCLUDE):
        return "restaurants"
    return None


def place_geoid(city: str) -> str:
    meta = MARKETS[city]
    return f"{meta['state_fips']}{meta['place_fips']}"
