"""Geographic scope resolution for city, ZIP/ZCTA, radius, and lat/lng queries."""

from __future__ import annotations

from typing import Any

from app.geo import CITIES, city_centroid, city_from_zip, haversine_miles, normalize_city, normalize_zip
from app.geo_live.geometry import point_in_geometry
from app.geo_live.metrics import area_sq_mi_from_aland, business_density, businesses_per_10k, population_density


def feature_centroid(feature: dict[str, Any] | None) -> tuple[float, float] | None:
    if not feature:
        return None
    props = feature.get("properties") or {}
    if props.get("intpt_lat") is not None and props.get("intpt_lng") is not None:
        return float(props["intpt_lat"]), float(props["intpt_lng"])
    geom = feature.get("geometry") or {}
    coords: list[tuple[float, float]] = []

    def walk(node: Any) -> None:
        if isinstance(node, (list, tuple)) and node and isinstance(node[0], (int, float)):
            coords.append((float(node[1]), float(node[0])))
            return
        if isinstance(node, (list, tuple)):
            for child in node:
                walk(child)

    walk(geom.get("coordinates"))
    if not coords:
        return None
    return sum(p[0] for p in coords) / len(coords), sum(p[1] for p in coords) / len(coords)


def resolve_geographic_scope(
    *,
    city: str | None = None,
    zip_code: str | None = None,
    radius_miles: float | None = None,
    lat: float | None = None,
    lng: float | None = None,
    zip_features: list[dict[str, Any]] | None = None,
    city_features: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    z = normalize_zip(zip_code)
    resolved_city = normalize_city(city) or (city_from_zip(z) if z else None) or city
    origin = None
    origin_source = None
    if lat is not None and lng is not None:
        origin = (float(lat), float(lng))
        origin_source = "explicit_lat_lng"
    elif z:
        zfeat = next((f for f in (zip_features or []) if f.get("properties", {}).get("zip_code") == z), None)
        origin = feature_centroid(zfeat)
        origin_source = "zcta_centroid" if origin else None
    elif resolved_city:
        cfeat = next((f for f in (city_features or []) if f.get("properties", {}).get("city") == resolved_city), None)
        origin = feature_centroid(cfeat) or city_centroid(resolved_city)
        origin_source = "city_centroid" if origin else None

    if radius_miles is not None and origin is not None:
        scope_type = "radius"
        boundary_id = None
    elif z:
        scope_type = "zip"
        boundary_id = z
    elif resolved_city:
        scope_type = "city"
        boundary_id = resolved_city
    elif origin is not None:
        scope_type = "lat_lng"
        boundary_id = None
    else:
        scope_type = "unspecified"
        boundary_id = None

    return {
        "scope_type": scope_type,
        "city": resolved_city,
        "zip_code": z,
        "origin": {"lat": origin[0], "lng": origin[1]} if origin else None,
        "origin_source": origin_source,
        "radius_miles": radius_miles if scope_type == "radius" else None,
        "boundary_id": boundary_id,
        "denominator_scope": scope_type,
        "exact": scope_type in {"city", "zip"},
        "estimation": None,
    }


def filter_competitors_for_scope(
    records: list[dict[str, Any]],
    scope: dict[str, Any],
    *,
    zip_features: list[dict[str, Any]] | None = None,
    city_features: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    scope_type = scope["scope_type"]
    origin = scope.get("origin")
    radius = scope.get("radius_miles")
    out = []
    zfeat = None
    cfeat = None
    if scope_type == "zip":
        zfeat = next((f for f in (zip_features or []) if f.get("properties", {}).get("zip_code") == scope.get("zip_code")), None)
    if scope_type == "city":
        cfeat = next((f for f in (city_features or []) if f.get("properties", {}).get("city") == scope.get("city")), None)

    for rec in records:
        lat, lng = rec.get("lat"), rec.get("lng")
        if lat is None or lng is None:
            continue
        if scope_type == "radius" and origin and radius is not None:
            if haversine_miles(origin["lat"], origin["lng"], float(lat), float(lng)) <= float(radius):
                out.append(rec)
        elif scope_type == "zip":
            if zfeat and point_in_geometry(float(lng), float(lat), zfeat.get("geometry")):
                out.append(rec)
            elif not zfeat and rec.get("zip_code") == scope.get("zip_code"):
                out.append(rec)
        elif scope_type == "city":
            # City membership was assigned from the TIGER polygon at ingest.
            if rec.get("city") == scope.get("city"):
                out.append(rec)
            elif cfeat and point_in_geometry(float(lng), float(lat), cfeat.get("geometry")):
                out.append(rec)
        elif scope_type == "lat_lng" and origin:
            # A point query without radius uses a 1-mile neighborhood and labels that choice.
            if haversine_miles(origin["lat"], origin["lng"], float(lat), float(lng)) <= 1.0:
                out.append(rec)
        else:
            out.append(rec)
    return out


def population_for_scope(
    scope: dict[str, Any],
    *,
    markets: list[dict[str, Any]],
    zip_features: list[dict[str, Any]],
) -> dict[str, Any]:
    scope_type = scope["scope_type"]
    if scope_type == "city":
        market = next((m for m in markets if m["city"] == scope.get("city")), None)
        if not market:
            return _unavailable_population("City is outside the cached catalog.")
        return {
            "population": market.get("population"),
            "area_sq_mi": market.get("area_sq_mi"),
            "median_household_income": market.get("median_household_income"),
            "median_age": market.get("median_age"),
            "population_growth_pct": market.get("population_growth_pct"),
            "exact": True,
            "methodology": "acs_2020_2024_place",
            "uncertainty_note": "ACS 5-year place estimate for the incorporated city.",
            "denominator_scope": "city",
        }
    if scope_type == "zip":
        zfeat = next((f for f in zip_features if f.get("properties", {}).get("zip_code") == scope.get("zip_code")), None)
        if not zfeat:
            return _unavailable_population("ZCTA boundary is not in the cached catalog ZIP set.")
        props = zfeat["properties"]
        area = area_sq_mi_from_aland(props.get("aland_sq_m"))
        return {
            "population": props.get("population_2020"),
            "area_sq_mi": None if area is None else round(area, 3),
            "median_household_income": None,
            "median_age": None,
            "population_growth_pct": None,
            "exact": True,
            "methodology": "census_2020_zcta_pop100",
            "uncertainty_note": "ZIP population is the 2020 Census ZCTA count, not the ACS city estimate. Income and age are unavailable at this ZIP scope.",
            "denominator_scope": "zip",
        }
    if scope_type in {"radius", "lat_lng"}:
        origin = scope.get("origin")
        radius = scope.get("radius_miles") if scope_type == "radius" else 1.0
        if not origin or radius is None:
            return _unavailable_population("Radius origin is missing.")
        included = []
        for feat in zip_features:
            centroid = feature_centroid(feat)
            if centroid and haversine_miles(origin["lat"], origin["lng"], centroid[0], centroid[1]) <= float(radius):
                included.append(feat)
        if not included:
            return _unavailable_population(
                "No cached ZCTA centroid falls inside the requested radius, so radius population is unavailable."
            )
        population = sum(float(f["properties"].get("population_2020") or 0) for f in included)
        area = sum(area_sq_mi_from_aland(f["properties"].get("aland_sq_m")) or 0 for f in included)
        return {
            "population": population,
            "area_sq_mi": round(area, 3) if area else None,
            "median_household_income": None,
            "median_age": None,
            "population_growth_pct": None,
            "exact": False,
            "methodology": "centroid_in_radius_zcta_aggregation",
            "uncertainty_note": (
                "Radius population sums 2020 Census POP100 for catalog ZCTAs whose centroid lies inside the radius. "
                "Catalog ZIP coverage is incomplete, and centroid inclusion is an approximation, not an exact radius population."
            ),
            "denominator_scope": "radius_estimated",
            "zcta_ids": [f["properties"]["zip_code"] for f in included],
        }
    return _unavailable_population("Geographic scope could not be resolved.")


def scoped_density(population: float | None, businesses: int, area_sq_mi: float | None) -> dict[str, Any]:
    return {
        "population_density_per_sq_mi": population_density(population, area_sq_mi),
        "business_density_per_sq_mi": business_density(businesses, area_sq_mi),
        "businesses_per_10k_residents": businesses_per_10k(businesses, population),
    }


def _unavailable_population(reason: str) -> dict[str, Any]:
    return {
        "population": None,
        "area_sq_mi": None,
        "median_household_income": None,
        "median_age": None,
        "population_growth_pct": None,
        "exact": False,
        "methodology": "unavailable",
        "uncertainty_note": reason,
        "denominator_scope": "unavailable",
    }
