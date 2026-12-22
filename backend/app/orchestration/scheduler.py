"""Scheduled execution interface. Recurring external jobs stay off by default."""

from __future__ import annotations

import os
from typing import Any

from app.engine.errors import GuardrailError


def scheduler_status() -> dict[str, Any]:
    enabled = os.getenv("GAPSCOUT_SCHEDULER_ENABLED") == "1"
    authorized = os.getenv("GAPSCOUT_FOUNDER_AUTHORIZED_SCHEDULES") == "1"
    return {
        "enabled": enabled and authorized,
        "scheduler_flag": enabled,
        "founder_authorized": authorized,
        "note": "Scheduled execution is disabled unless both GAPSCOUT_SCHEDULER_ENABLED=1 and GAPSCOUT_FOUNDER_AUTHORIZED_SCHEDULES=1.",
    }


def request_schedule(job_request: dict[str, Any], *, cron: str | None = None) -> dict[str, Any]:
    status = scheduler_status()
    if not status["enabled"]:
        raise GuardrailError(
            "schedule_not_authorized",
            "Scheduled or recurring research jobs require founder authorization and are disabled by default.",
            details=status,
        )
    return {"status": "scheduled", "cron": cron, "request": job_request, "scheduler": status}
