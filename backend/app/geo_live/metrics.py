"""Density, growth, and per-capita calculations for real public geography."""

from __future__ import annotations

from typing import Any


SQ_M_PER_SQ_MI = 2_589_988.110336
SQ_M_PER_SQ_KM = 1_000_000.0


def safe_div(numer: float | None, denom: float | None) -> float | None:
    if numer is None or denom in (None, 0):
        return None
    return numer / denom


def area_sq_mi_from_aland(aland_sq_m: float | None) -> float | None:
    if aland_sq_m in (None, 0):
        return None
    return aland_sq_m / SQ_M_PER_SQ_MI


def area_sq_km_from_aland(aland_sq_m: float | None) -> float | None:
    if aland_sq_m in (None, 0):
        return None
    return aland_sq_m / SQ_M_PER_SQ_KM


def population_density(population: float | None, area_sq_mi: float | None) -> float | None:
    value = safe_div(population, area_sq_mi)
    return None if value is None else round(value, 2)


def business_density(business_count: float | None, area_sq_mi: float | None) -> float | None:
    value = safe_div(business_count, area_sq_mi)
    return None if value is None else round(value, 3)


def businesses_per_10k(business_count: float | None, population: float | None) -> float | None:
    value = safe_div(None if business_count is None else business_count * 10000.0, population)
    return None if value is None else round(value, 3)


def population_growth_pct(latest: float | None, prior: float | None) -> float | None:
    if latest is None or prior in (None, 0):
        return None
    return round(((latest - prior) / prior) * 100.0, 3)


def age_share(part: float | None, total: float | None) -> float | None:
    value = safe_div(part, total)
    return None if value is None else round(value * 100.0, 2)


def parse_acs_number(value: Any) -> float | None:
    if value in (None, "", "null"):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    # Census jam / annotation values are large negatives.
    if number <= -111111111:
        return None
    return number


def unavailable(metric: str, reason: str) -> dict[str, Any]:
    return {"metric": metric, "available": False, "value": None, "reason": reason}
