"""Industry-specific competitor relevance classification.

Broad industry mapping keeps a place in a GapScout industry bucket.
Relationship labels say whether that place is a direct competitor or only a
substitute, indirect, or adjacent provider. Capabilities that cannot be
established from Overture categories or the business name stay unlabeled.
"""

from __future__ import annotations

import re
from typing import Any

RELATIONSHIPS = (
    "direct_competitor",
    "close_substitute",
    "indirect_competitor",
    "adjacent_industry",
    "unclassified",
)

# Transparent category-mapping tables used by classification and the API.
CATEGORY_MAPPING_TABLES: dict[str, dict[str, list[str]]] = {
    "ice_cream_dessert": {
        "direct_competitor": [
            "ice_cream_shop",
            "gelato_shop",
            "frozen_yogurt_shop",
            "shaved_ice_shop",
        ],
        "close_substitute": ["dessert_shop", "bakery", "cupcake_shop", "donut_shop", "pie_shop"],
        "indirect_competitor": ["pretzel_shop"],
        "adjacent_industry": ["coffee_shop", "cafe"],
    },
    "coffee_shops": {
        "direct_competitor": ["coffee_shop", "coffee_roastery"],
        "close_substitute": ["cafe", "hong_kong_style_cafe"],
        "indirect_competitor": ["bakery", "bubble_tea_shop"],
        "adjacent_industry": ["internet_cafe", "animal_cafe"],
    },
    "mobile_detailing": {
        "direct_competitor": ["mobile_car_wash"],
        "close_substitute": ["auto_detailing", "car_detailing"],
        "indirect_competitor": ["car_wash"],
        "adjacent_industry": ["automotive_repair", "oil_change_station"],
    },
    "automotive_repair": {
        "direct_competitor": [
            "automotive_repair",
            "auto_repair",
            "engine_repair_service",
            "brake_service_and_repair",
            "transmission_repair",
            "auto_electrical_repair",
            "exhaust_and_muffler_repair",
            "hybrid_car_repair",
        ],
        "close_substitute": [
            "oil_change_station",
            "tire_shop",
            "tire_dealer_and_repair",
            "auto_body_shop",
            "wheel_and_rim_repair",
        ],
        "indirect_competitor": ["diy_auto_shop", "trailer_repair"],
        "adjacent_industry": ["car_wash", "auto_detailing"],
    },
    "gyms_fitness": {
        "direct_competitor": ["gym", "fitness_center", "gym_or_fitness_center", "crossfit_gym"],
        "close_substitute": ["yoga_studio", "pilates_studio", "cycle_studio", "boxing_gym", "fitness_studio"],
        "indirect_competitor": ["martial_arts_club"],
        "adjacent_industry": ["sport_or_recreation_club"],
    },
    "home_services": {
        "direct_competitor": ["plumbing", "plumber", "electrician", "hvac_service", "hvac", "handyman"],
        "close_substitute": ["contractor", "roofing", "carpenter", "painting", "home_service"],
        "indirect_competitor": ["landscaping", "garage_door_service", "flooring_contractor", "appliance_repair_service"],
        "adjacent_industry": [
            "key_and_locksmith",
            "mover",
            "pest_control_service",
            "security_systems",
            "tree_service",
            "masonry_concrete",
            "recycling_center",
            "gardener",
        ],
    },
    "pet_grooming": {
        "direct_competitor": ["pet_groomer", "pet_grooming", "pet_grooming_service"],
        "close_substitute": ["pet_service"],
        "indirect_competitor": ["pet_sitting", "pet_boarding"],
        "adjacent_industry": ["veterinarian", "pet_store"],
    },
    "restaurants": {
        "direct_competitor": [
            "restaurant",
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
            "korean_restaurant",
        ],
        "close_substitute": ["fast_food_restaurant", "sandwich_shop", "casual_eatery"],
        "indirect_competitor": ["food_truck_stand"],
        "adjacent_industry": ["coffee_shop", "cafe", "bakery", "bar"],
    },
    "beauty_wellness": {
        "direct_competitor": ["beauty_salon", "hair_salon", "hair_stylist", "barber", "nail_salon"],
        "close_substitute": ["spa", "day_spa", "massage_therapy", "skin_care_and_makeup", "waxing"],
        "indirect_competitor": ["medical_spa", "personal_or_beauty_service", "wellness_service"],
        "adjacent_industry": ["tattoo_and_piercing", "weight_loss_center", "nutrition_service"],
    },
    "residential_cleaning": {
        "direct_competitor": ["home_cleaning", "house_cleaning"],
        "close_substitute": ["cleaning_service", "carpet_cleaning"],
        "indirect_competitor": ["janitorial_service"],
        "adjacent_industry": ["office_cleaning", "industrial_cleaning_service"],
    },
}

FROZEN_DESSERT_NAME = re.compile(r"\b(ice[\s-]?cream|gelato|frozen yogurt|froyo|soft[\s-]?serve|shaved ice)\b", re.I)
MOBILE_DETAIL_NAME = re.compile(r"\bmobile\b.{0,24}\bdetail|\bdetail.{0,24}\bmobile\b|\bmobile detailing\b", re.I)
DETAIL_NAME = re.compile(r"\bdetail(ing)?\b", re.I)
COFFEE_NAME = re.compile(r"\b(coffee|espresso|cafe|café)\b", re.I)


def _tokens(record: dict[str, Any]) -> set[str]:
    values = [
        record.get("taxonomy_primary"),
        record.get("basic_category"),
        record.get("source_taxonomy_primary"),
        record.get("source_basic_category"),
        *(record.get("source_categories") or []),
        *(record.get("hierarchy") or []),
    ]
    return {str(v) for v in values if v}


def classify_competitor(record: dict[str, Any], industry: str | None = None) -> dict[str, Any]:
    """Return relationship metadata for one mapped place and target industry."""
    slug = industry or record.get("industry")
    name = record.get("name") or ""
    tokens = _tokens(record)
    table = CATEGORY_MAPPING_TABLES.get(slug or "", {})

    relationship = "unclassified"
    confidence = "low"
    rule = "no_matching_rule"
    evidence: list[str] = []

    if slug == "mobile_detailing":
        if MOBILE_DETAIL_NAME.search(name) or "mobile_car_wash" in tokens:
            relationship, confidence, rule = "direct_competitor", "high", "explicit_mobile_detailing_evidence"
            evidence.append("name_or_category_indicates_mobile_detailing")
        elif tokens & {"auto_detailing", "car_detailing"} or DETAIL_NAME.search(name):
            relationship, confidence, rule = "close_substitute", "medium", "detailing_without_mobile_evidence"
            evidence.append("detailing_category_or_name_without_mobile_capability")
        elif "car_wash" in tokens:
            relationship, confidence, rule = "indirect_competitor", "medium", "car_wash_is_not_mobile_detailing"
            evidence.append("car_wash_category")
        elif tokens & {"automotive_repair", "oil_change_station"}:
            relationship, confidence, rule = "adjacent_industry", "medium", "auto_service_adjacent_to_detailing"
    elif slug == "ice_cream_dessert":
        if tokens & {"ice_cream_shop", "gelato_shop", "frozen_yogurt_shop", "shaved_ice_shop"} or FROZEN_DESSERT_NAME.search(name):
            relationship, confidence, rule = "direct_competitor", "high", "frozen_dessert_category_or_name"
            evidence.append("frozen_dessert_evidence")
        elif "dessert_shop" in tokens:
            relationship, confidence, rule = "close_substitute", "medium", "dessert_shop_without_frozen_evidence"
            evidence.append("dessert_shop_category")
        elif tokens & {"bakery", "cupcake_shop", "donut_shop", "pie_shop"}:
            relationship, confidence, rule = "close_substitute", "high", "bakery_or_pastry_is_not_ice_cream"
            evidence.append("bakery_or_pastry_category")
        elif "pretzel_shop" in tokens:
            relationship, confidence, rule = "indirect_competitor", "medium", "pretzel_shop_indirect_dessert"
    elif slug == "gyms_fitness" and tokens & {"gym", "fitness_center", "gym_or_fitness_center", "crossfit_gym"}:
        if re.search(r"\b(hotel|inn|suites|school|university|apartment|residence)\b", name, re.I):
            relationship, confidence, rule = "adjacent_industry", "medium", "amenity_gym_not_established_as_public_fitness_business"
            evidence.append("name_indicates_hotel_school_or_residential_amenity")
        else:
            relationship, confidence, rule = "direct_competitor", "high", "gym_category"
            evidence.append("gym_category")
    elif slug == "coffee_shops":
        if tokens & {"coffee_shop", "coffee_roastery"}:
            relationship, confidence, rule = "direct_competitor", "high", "coffee_category"
        elif tokens & {"cafe", "hong_kong_style_cafe"} or COFFEE_NAME.search(name):
            relationship, confidence, rule = "close_substitute", "medium", "cafe_may_sell_coffee_without_being_a_coffee_shop"
        elif tokens & {"internet_cafe", "animal_cafe"}:
            relationship, confidence, rule = "adjacent_industry", "high", "non_coffee_cafe_format"
        elif "bakery" in tokens:
            relationship, confidence, rule = "indirect_competitor", "medium", "bakery_adjacent_to_coffee"
    else:
        for label in ("direct_competitor", "close_substitute", "indirect_competitor", "adjacent_industry"):
            matched = tokens & set(table.get(label) or [])
            if matched:
                relationship = label
                confidence = "high" if label == "direct_competitor" else "medium"
                rule = f"{slug}_{label}_category"
                evidence.append(sorted(matched)[0])
                break

    if relationship == "unclassified" and slug:
        # Broad industry mapping placed the record in this bucket, but the
        # source category is not specific enough to claim a direct relationship.
        relationship = "unclassified"
        confidence = "low"
        rule = "mapped_industry_without_specific_relationship_evidence"
        evidence.append("broad_industry_mapping_only")

    return {
        "relationship": relationship,
        "classification_confidence": confidence,
        "classification_rule": rule,
        "classification_evidence": evidence,
        "target_industry": slug,
    }


def mapping_tables_payload() -> dict[str, Any]:
    return {
        "relationships": list(RELATIONSHIPS),
        "tables": CATEGORY_MAPPING_TABLES,
        "notes": [
            "Car washes are not treated as direct mobile detailing providers unless mobile detailing evidence is present.",
            "Bakeries are not treated as direct ice cream competitors unless frozen-dessert evidence is present.",
            "A detailing shop without mobile evidence is a close substitute; mobile capability is not invented.",
            "Broad mapped counts include every relationship. Qualified direct counts include only direct_competitor.",
        ],
    }


def relationship_breakdown(records: list[dict[str, Any]]) -> dict[str, int]:
    counts = {key: 0 for key in RELATIONSHIPS}
    for rec in records:
        key = rec.get("relationship") or "unclassified"
        counts[key] = counts.get(key, 0) + 1
    return counts
