"""FastAPI endpoints for research skills and persistent research jobs."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

from app.database import get_db
from app.demand.store import list_feedback_records
from app.deps import get_current_user
from app.engine.reports import render_research_report
from app.models import User
from sqlalchemy.orm import Session
from app.orchestration.orchestrator import ResearchOrchestrator
from app.orchestration.roles import RESEARCH_ROLES, TASK_GRAPH
from app.orchestration.scheduler import scheduler_status
from app.orchestration.store import ResearchStore
from app.skills.registry import SKILL_NAMES, execute_skill, list_skills

router = APIRouter(tags=["research"])


class ResearchJobCreate(BaseModel):
    location: str = "San Jose, CA"
    radius_miles: float = Field(default=15, alias="radius")
    industry: str = "any"
    budget: float | None = 100000
    opportunities: int = 5
    dataset_path: str | None = None
    provider: str = "deterministic"
    max_cost_usd: float = 0.0
    max_retries: int = 2
    max_iterations: int = 12
    timeout_seconds: float | None = None
    allow_synthetic: bool = False
    allow_unknown: bool = False
    allow_unverified_public: bool = False
    output: str = "json"
    schedule: bool = False

    model_config = {"populate_by_name": True}


class SkillRunRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)


def _store() -> ResearchStore:
    return ResearchStore()


PUBLIC_REQUEST_FIELDS = (
    "location",
    "radius_miles",
    "radius",
    "industry",
    "budget",
    "opportunities",
    "allow_synthetic",
    "allow_unknown",
    "allow_unverified_public",
    "provider",
    "output",
)


def _public_request(request: dict[str, Any] | None) -> dict[str, Any]:
    raw = request or {}
    return {key: raw.get(key) for key in PUBLIC_REQUEST_FIELDS if key in raw}


def _public_logs(logs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cleaned = []
    for item in logs:
        payload = dict(item.get("payload") or item.get("detail") or {})
        if "request" in payload:
            payload["request"] = _public_request(payload.get("request") if isinstance(payload.get("request"), dict) else {})
        payload.pop("consumer_feedback", None)
        cleaned.append({**item, "payload": payload, "detail": payload})
    return cleaned


def _public_job(job: dict[str, Any]) -> dict[str, Any]:
    result = job.get("result") or {}
    market = result.get("market") or {}
    return {
        "id": job["id"],
        "status": job["status"],
        "request": _public_request(job.get("request") if isinstance(job.get("request"), dict) else {}),
        "cost_usd": job["cost_usd"],
        "error": job.get("error"),
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
        "approval": (job.get("state") or {}).get("approval"),
        "completed_tasks": (job.get("state") or {}).get("completed_tasks"),
        "sample_size": market.get("sample_size"),
        "data_origin": market.get("data_origin"),
        "is_synthetic": market.get("is_synthetic"),
        "origin_counts": market.get("origin_counts"),
        "excluded_synthetic": market.get("excluded_synthetic"),
        "excluded_synthetic_commercial": market.get("excluded_synthetic_commercial"),
        "excluded_unknown_commercial": market.get("excluded_unknown_commercial"),
        "excluded_missing_commercial_rights": market.get("excluded_missing_commercial_rights"),
        "pre_filter_data_origin": market.get("pre_filter_data_origin"),
        "retained_data_origin": market.get("retained_data_origin"),
        "geo_exclusions": market.get("geo_exclusions"),
        "warnings": market.get("warnings"),
        "capability_transparency": result.get("capability_transparency"),
        "report_available": bool(result.get("report")),
        "ranking_eligibility": market.get("ranking_eligibility"),
        "evidence_coverage": market.get("evidence_coverage"),
        "insufficient_data_explanation": market.get("insufficient_data_explanation"),
        "data_coverage": market.get("data_coverage"),
        "evidence_quality": market.get("evidence_quality"),
        "evidence_sufficiency": market.get("evidence_sufficiency"),
    }


@router.get("/api/skills")
def api_list_skills(user: User = Depends(get_current_user)):
    return {"skills": list_skills()}


@router.post("/api/skills/{skill_name}/run")
def api_run_skill(skill_name: str, body: SkillRunRequest, user: User = Depends(get_current_user)):
    if skill_name not in SKILL_NAMES:
        raise HTTPException(status_code=404, detail="Unknown skill")
    return execute_skill(skill_name, body.payload)


@router.get("/api/research/roles")
def api_roles(user: User = Depends(get_current_user)):
    return {"roles": RESEARCH_ROLES, "task_graph": TASK_GRAPH, "scheduler": scheduler_status()}


@router.post("/api/research/jobs")
def api_create_job(body: ResearchJobCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    request = body.model_dump()
    request["org_id"] = user.org_id
    request["user_id"] = user.id
    request["consumer_feedback"] = list_feedback_records(db, user.org_id)
    if not request.get("dataset_path") and not request.get("allow_synthetic"):
        from app.demand.snapshot import real_demand_snapshot_path, snapshot_available

        if snapshot_available() and str(request.get("location") or "").lower().startswith("san jose"):
            request["dataset_path"] = str(real_demand_snapshot_path())
    job = ResearchOrchestrator(_store()).submit(request, run=True)
    return _public_job(job) | {"result_status": job["status"]}


@router.get("/api/research/jobs")
def api_list_jobs(user: User = Depends(get_current_user)):
    jobs = []
    for job in _store().list_jobs():
        if (job.get("request") or {}).get("org_id") in {None, user.org_id}:
            jobs.append(_public_job(job))
    return jobs


@router.get("/api/research/jobs/{job_id}")
def api_get_job(job_id: str, user: User = Depends(get_current_user)):
    job = _store().get_job(job_id)
    if job is None or (job.get("request") or {}).get("org_id") not in {None, user.org_id}:
        raise HTTPException(status_code=404, detail="Job not found")
    public = _public_job(job)
    public["logs"] = _public_logs(_store().logs(job_id))
    public["report"] = (job.get("result") or {}).get("report")
    return public


@router.post("/api/research/jobs/{job_id}/approve")
def api_approve_job(job_id: str, user: User = Depends(get_current_user)):
    store = _store()
    job = store.get_job(job_id)
    if job is None or (job.get("request") or {}).get("org_id") not in {None, user.org_id}:
        raise HTTPException(status_code=404, detail="Job not found")
    updated = ResearchOrchestrator(store).approve(job_id)
    return _public_job(updated)


@router.get("/api/research/jobs/{job_id}/report.json")
def api_report_json(job_id: str, user: User = Depends(get_current_user)):
    job = _owned_complete(job_id, user)
    return render_research_report(job["result"], fmt="json")


@router.get("/api/research/jobs/{job_id}/report.md")
def api_report_md(job_id: str, user: User = Depends(get_current_user)):
    job = _owned_complete(job_id, user)
    return PlainTextResponse(render_research_report(job["result"], fmt="md"), media_type="text/markdown")


@router.get("/api/research/jobs/{job_id}/report.html", response_class=HTMLResponse)
def api_report_html(job_id: str, user: User = Depends(get_current_user)):
    job = _owned_complete(job_id, user)
    return HTMLResponse(render_research_report(job["result"], fmt="html"))


@router.get("/api/research/jobs/{job_id}/report.pdf")
def api_report_pdf(job_id: str, user: User = Depends(get_current_user)):
    job = _owned_complete(job_id, user)
    data = render_research_report(job["result"], fmt="pdf")
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="gapscout-research-{job_id}.pdf"'},
    )


def _owned_complete(job_id: str, user: User) -> dict[str, Any]:
    job = _store().get_job(job_id)
    if job is None or (job.get("request") or {}).get("org_id") not in {None, user.org_id}:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "complete" or not job.get("result"):
        raise HTTPException(status_code=400, detail="Research job is not complete")
    return job
