#!/usr/bin/env python3
"""Generate the labeled synthetic Bay Area seed dataset.

All records are fictional demonstration data. Names, reviews, and businesses
do not represent real companies or consumers.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.geo import CITIES, INDUSTRIES

OUT = Path(__file__).resolve().parent / "synthetic_bay_area_reviews.json"

PREFIXES = {
    "ice_cream_dessert": ["Scoop", "Frost", "Sugar", "Nightcone", "Berry"],
    "coffee_shops": ["Harbor", "Oak", "Mission", "Daybreak", "Cedar"],
    "automotive_repair": ["Apex", "Valley", "Precision", "Southbay", "Torque"],
    "mobile_detailing": ["Shine", "MobileGlow", "DetailDash", "Aqua", "Lumen"],
    "gyms_fitness": ["Forge", "Pulse", "Ironwood", "Peak", "Studio"],
    "home_services": ["TrueLine", "HomeGuard", "BayFix", "Reliable", "Northstar"],
    "pet_grooming": ["Paw", "Wag", "CoatCare", "HappyTail", "Suds"],
    "restaurants": ["Table", "Grove", "Hearth", "Market", "Saffron"],
    "beauty_wellness": ["Lumen", "Aura", "Bloom", "Silk", "Haven"],
    "residential_cleaning": ["ClearHome", "Nest", "BrightRoom", "TidyBay", "FreshStart"],
}

SUFFIXES = {
    "ice_cream_dessert": "Creamery",
    "coffee_shops": "Coffee",
    "automotive_repair": "Auto",
    "mobile_detailing": "Detailing",
    "gyms_fitness": "Fitness",
    "home_services": "Home Services",
    "pet_grooming": "Pet Spa",
    "restaurants": "Kitchen",
    "beauty_wellness": "Studio",
    "residential_cleaning": "Cleaning",
}

# Planted market gaps so the intelligence engine has detectable patterns.
PLANTED = {
    ("Campbell", "ice_cream_dessert"): [
        "I have to drive 30 minutes every weekend just to find a decent late-night dessert place. I wish Campbell had something open after 9.",
        "Would pay extra for late-night ice cream nearby. We always end up driving 25 minutes to San Jose.",
        "Looking for a dessert shop that stays open late. Nothing in Campbell after dinner.",
        "Please stay open later. Families here need a late-night dessert option.",
    ],
    ("Los Gatos", "home_services"): [
        "Trying to find a reliable plumber in Los Gatos. Everyone is booked out for weeks.",
        "I wish there were more home services that actually call back. We need someone this month.",
        "Would pay more for a contractor who shows up. Hard to find anyone nearby.",
        "Homeowners here are struggling to find an electrician. Please add weekend appointments.",
    ],
    ("San Jose", "gyms_fitness"): [
        "The gym is overcrowded after work. I waited 20 minutes for a bench and left.",
        "Too crowded and no machines available. Considering switching if a less packed gym opens.",
        "Overpriced membership for how packed it is. Poor service at the front desk.",
        "I wish they would limit memberships. The evening crowd is ridiculous.",
    ],
    ("Cupertino", "coffee_shops"): [
        "Closes early and limited hours. I need coffee after 6 and they are already closed.",
        "Please stay open later. Cupertino needs a coffee shop with evening hours.",
        "Would love weekend hours. The shop wasn't open when I needed it.",
        "Looking for a cafe open late for studying. Nothing nearby stays open.",
    ],
    ("Santa Cruz", "pet_grooming"): [
        "Couldn't book a grooming appointment for three weeks. Waitlist is ridiculous.",
        "I wish there were more pet groomers. We need weekend availability.",
        "Would pay extra for a groomer who can see my dog this week.",
        "Trying to find a groomer nearby. Everyone is booked out.",
    ],
    ("Saratoga", "residential_cleaning"): [
        "Hard to find a cleaner who actually shows up. Overpriced for missed appointments.",
        "I wish Saratoga had more reliable residential cleaning. We need a recurring service.",
        "Would pay more for a team that communicates. Never called back.",
        "Looking for house cleaning with weekend slots. Nothing available.",
    ],
    ("Sunnyvale", "automotive_repair"): [
        "Never called back about the repair estimate. Communication problems the whole time.",
        "Waited two hours past the promised time. Poor service and no update.",
        "I wish shops here would text status updates. Tired of chasing them.",
        "Overpriced brake job and they didn't call back.",
    ],
    ("Santa Clara", "mobile_detailing"): [
        "No weekend availability for mobile detailing. I need Saturday service.",
        "Couldn't book anyone for the weekend. Looking for mobile detailing that works Saturdays.",
        "Please offer weekend hours. Weekday-only detailing does not work for us.",
        "Would pay extra for Saturday mobile detailing in Santa Clara.",
    ],
    ("San Jose", "restaurants"): [
        "Waited 45 minutes for a table even with a reservation. Slow service after that.",
        "I wish they took reservations seriously. The wait was ridiculous.",
        "Overpriced for the quality. We will not come back.",
        "Rude staff and a long line. Disappointed.",
    ],
    ("Campbell", "beauty_wellness"): [
        "Limited evening appointments. I need a salon open after work.",
        "Couldn't book anything except midday. Please add evening hours.",
        "Would love Saturday availability. Booked out for weeks.",
        "Looking for a wellness studio with later hours in Campbell.",
    ],
}

GENERIC_POS = [
    "Friendly staff and clean space. I would recommend this place.",
    "Great quality and easy to work with. Really happy with the visit.",
    "Professional service and fair prices. Will come back.",
    "Delicious and fresh. Best experience we have had locally.",
    "Quick appointment and helpful team. Outstanding.",
]
GENERIC_NEU = [
    "It was fine. Nothing special but nothing terrible either.",
    "Average experience. Might return if I am nearby.",
    "Okay service. Prices seemed typical for the area.",
]
GENERIC_NEG = [
    "Slow service and I waited longer than expected.",
    "A bit overpriced for what we received.",
    "Staff seemed rushed and the space was messy.",
    "Quality was mediocre and I was disappointed.",
]


def jitter(lat: float, lng: float, rng: random.Random) -> tuple[float, float]:
    return lat + rng.uniform(-0.03, 0.03), lng + rng.uniform(-0.03, 0.03)


def main() -> None:
    rng = random.Random(42)
    businesses = []
    reviews = []
    start = datetime(2024, 6, 1, tzinfo=timezone.utc)
    biz_n = 0
    rev_n = 0

    for city, meta in CITIES.items():
        for industry, imeta in INDUSTRIES.items():
            n_biz = 4
            for i in range(n_biz):
                biz_n += 1
                prefix = PREFIXES[industry][i % len(PREFIXES[industry])]
                name = f"Demo {prefix} {SUFFIXES[industry]} {city.split()[0]} {i+1}"
                zip_code = meta["zips"][i % len(meta["zips"])]
                lat, lng = jitter(meta["lat"], meta["lng"], rng)
                businesses.append(
                    {
                        "name": name,
                        "industry": industry,
                        "city": city,
                        "zip": zip_code,
                        "lat": round(lat, 5),
                        "lng": round(lng, 5),
                        "is_synthetic": True,
                    }
                )
                planted = PLANTED.get((city, industry), [])
                n_reviews = 6 if planted else 5
                for j in range(n_reviews):
                    rev_n += 1
                    if planted and j < len(planted) and i == 0:
                        text = planted[j]
                        rating = rng.choice([1, 2, 2, 3])
                    elif planted and i == 1 and j < 2:
                        text = planted[j % len(planted)]
                        rating = rng.choice([2, 3])
                    else:
                        roll = rng.random()
                        if roll < 0.45:
                            text = rng.choice(GENERIC_POS)
                            rating = rng.choice([4, 5, 5])
                        elif roll < 0.7:
                            text = rng.choice(GENERIC_NEU)
                            rating = 3
                        else:
                            text = rng.choice(GENERIC_NEG)
                            rating = rng.choice([1, 2, 3])
                    # light lexical variety
                    if rng.random() < 0.3:
                        text = text + " " + rng.choice(["Local visit.", "Sharing for neighbors.", "Bay Area customer."])
                    reviewed_at = start + timedelta(days=rng.randint(0, 540), hours=rng.randint(0, 20))
                    reviews.append(
                        {
                            "external_id": f"syn-{rev_n:05d}",
                            "business_name": name,
                            "industry": industry,
                            "city": city,
                            "zip": zip_code,
                            "lat": round(lat, 5),
                            "lng": round(lng, 5),
                            "rating": rating,
                            "review_text": text,
                            "reviewed_at": reviewed_at.isoformat(),
                            "source": "gapscout_synthetic_seed",
                            "source_url": None,
                            "is_synthetic": True,
                            "disclaimer": "SYNTHETIC DEMONSTRATION REVIEW",
                        }
                    )

    # Duplicate a handful of records so ingestion dedup can be demonstrated.
    for rec in reviews[:12]:
        reviews.append(dict(rec))

    payload = {
        "dataset": {
            "name": "GapScout Synthetic Bay Area Seed v1",
            "is_synthetic": True,
            "disclaimer": (
                "SYNTHETIC DEMONSTRATION DATA. Fictional businesses and reviews generated "
                "for GapScout development. Not real consumer feedback."
            ),
            "cities": list(CITIES.keys()),
            "industries": list(INDUSTRIES.keys()),
            "business_count": len(businesses),
            "review_count_with_duplicates": len(reviews),
            "unique_review_target": rev_n,
        },
        "businesses": businesses,
        "reviews": reviews,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} businesses={len(businesses)} reviews={len(reviews)} unique_target={rev_n}")


if __name__ == "__main__":
    main()
