"""Numeric guardrail parsing and bounds checks.

Zero is a valid configured value. Callers must not use truthiness fallbacks
such as `value or default`, which would replace an explicit 0.
"""

from __future__ import annotations

from typing import Any

from app.engine.errors import GuardrailError

BOUNDS: dict[str, tuple[float, float]] = {
    "max_retries": (0, 10),
    "retry_limit": (0, 10),
    "max_iterations": (1, 50),
    "max_cost_usd": (0.0, 10000.0),
    "max_cost": (0.0, 10000.0),
    "timeout": (0.1, 3600.0),
    "timeout_seconds": (0.1, 3600.0),
    "opportunities": (1, 20),
    "radius": (0.1, 100.0),
    "radius_miles": (0.1, 100.0),
    "budget": (0.0, 100_000_000.0),
}


def first_present(mapping: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def parse_number(
    value: Any,
    *,
    name: str,
    default: float | int | None,
    as_int: bool = False,
    required: bool = False,
) -> float | int | None:
    if value is None:
        if required and default is None:
            raise GuardrailError("invalid_guardrail", f"{name} is required.", details={"name": name})
        value = default
        if value is None:
            return None
    try:
        number: float | int = int(value) if as_int else float(value)
    except (TypeError, ValueError) as exc:
        raise GuardrailError(
            "invalid_guardrail",
            f"{name} must be numeric.",
            details={"name": name, "value": value},
        ) from exc
    if name in BOUNDS:
        lo, hi = BOUNDS[name]
        if number < lo or number > hi:
            raise GuardrailError(
                "invalid_guardrail",
                f"{name} must be between {lo} and {hi}.",
                details={"name": name, "value": number, "min": lo, "max": hi},
            )
    return number


def resolve_guardrails(request: dict[str, Any]) -> dict[str, Any]:
    retry_raw = first_present(request, "max_retries", "retry_limit")
    cost_raw = first_present(request, "max_cost_usd", "max_cost")
    radius_raw = first_present(request, "radius_miles", "radius")
    timeout_raw = first_present(request, "timeout_seconds", "timeout")
    return {
        "max_retries": parse_number(retry_raw, name="max_retries", default=2, as_int=True),
        "max_iterations": parse_number(
            first_present(request, "max_iterations"), name="max_iterations", default=12, as_int=True
        ),
        "max_cost_usd": parse_number(cost_raw, name="max_cost_usd", default=0.0),
        "timeout_seconds": parse_number(timeout_raw, name="timeout_seconds", default=None),
        "opportunities": parse_number(
            first_present(request, "opportunities"), name="opportunities", default=5, as_int=True
        ),
        "radius_miles": parse_number(radius_raw, name="radius_miles", default=15.0),
        "budget": parse_number(first_present(request, "budget"), name="budget", default=None),
    }
