import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.cli import main
from app.orchestration.orchestrator import ResearchOrchestrator
from app.orchestration.providers import get_research_provider
from app.orchestration.scheduler import request_schedule, scheduler_status
from app.orchestration.store import ResearchStore
from app.engine.errors import GuardrailError
from tests.conftest import auth_header, register

SEED = Path(__file__).resolve().parents[1] / "data" / "synthetic_bay_area_reviews.json"


def test_scheduler_disabled_by_default():
    status = scheduler_status()
    assert status["enabled"] is False
    try:
        request_schedule({"location": "San Jose, CA"})
        assert False, "schedule should be blocked"
    except GuardrailError as exc:
        assert exc.code == "schedule_not_authorized"


def test_paid_provider_blocked_without_authorization():
    provider = get_research_provider("openai")
    try:
        provider.interpret("hello", max_cost_usd=0)
        assert False, "paid provider should be blocked"
    except GuardrailError as exc:
        assert exc.code == "paid_provider_blocked"


def test_end_to_end_research_job_and_resume(tmp_path):
    store = ResearchStore(tmp_path / "jobs.sqlite")
    orch = ResearchOrchestrator(store)
    job = orch.submit(
        {
            "location": "San Jose, CA",
            "radius_miles": 15,
            "industry": "any",
            "budget": 100000,
            "opportunities": 5,
            "dataset_path": str(SEED),
            "provider": "deterministic",
            "max_cost_usd": 0,
            "allow_synthetic": True,
        }
    )
    assert job["status"] == "complete", job.get("error")
    assert job["cost_usd"] == 0
    report = job["result"]["report"]
    sections = report["sections"]
    for key in [
        "executive_summary",
        "market_overview",
        "ranked_opportunities",
        "customer_demand_evidence",
        "competitor_weaknesses",
        "supply_demand_analysis",
        "geographic_analysis",
        "estimated_startup_economics",
        "confidence_intervals",
        "risk_assessment",
        "source_citations",
        "validation_experiments",
    ]:
        assert key in sections
    assert report["is_synthetic"] is True
    assert "SYNTHETIC" in report["disclaimer"]
    logs = store.logs(job["id"])
    assert any(item["event"] == "job_complete" for item in logs)
    # Resume path: completed tasks stay recorded.
    assert "report" in job["state"]["completed_tasks"]


def test_remote_provider_requires_human_approval(tmp_path):
    store = ResearchStore(tmp_path / "jobs.sqlite")
    job = ResearchOrchestrator(store).submit(
        {
            "location": "San Jose, CA",
            "dataset_path": str(SEED),
            "provider": "openai",
            "max_cost_usd": 0,
            "allow_synthetic": True,
        }
    )
    assert job["status"] == "awaiting_approval"
    assert "paid_or_remote_provider" in job["state"]["approval"]["reasons"]


def test_cli_research_writes_pdf_md_json(tmp_path):
    code = main(
        [
            "research",
            "--location",
            "San Jose, CA",
            "--radius",
            "15",
            "--industry",
            "any",
            "--budget",
            "100000",
            "--opportunities",
            "5",
            "--output",
            "pdf",
            "--dataset",
            str(SEED),
            "--provider",
            "deterministic",
            "--max-cost",
            "0",
            "--allow-synthetic",
            "--out-dir",
            str(tmp_path),
            "--out-stem",
            "cli-research",
            "--job-db",
            str(tmp_path / "jobs.sqlite"),
            "--no-cache",
        ]
    )
    assert code == 0
    pdf = (tmp_path / "cli-research.pdf").read_bytes()
    assert pdf[:4] == b"%PDF"
    md = (tmp_path / "cli-research.md").read_text(encoding="utf-8")
    assert "## 1. Executive summary" in md
    assert "## 12. Recommended validation experiments" in md
    assert "SYNTHETIC" in md
    payload = json.loads((tmp_path / "cli-research.json").read_text(encoding="utf-8"))
    assert payload["is_synthetic"] is True
    assert len(payload["sections"]) == 12


def test_research_api_job_and_skill_run(client: TestClient, tmp_path, monkeypatch):
    monkeypatch.setenv("GAPSCOUT_RESEARCH_DB", str(tmp_path / "api-jobs.sqlite"))
    user = register(client, "research@example.com", "Research Org")
    headers = auth_header(user["access_token"])
    skills = client.get("/api/skills", headers=headers)
    assert skills.status_code == 200
    assert len(skills.json()["skills"]) == 10
    created = client.post(
        "/api/research/jobs",
        headers=headers,
        json={
            "location": "San Jose, CA",
            "radius": 15,
            "industry": "any",
            "budget": 100000,
            "opportunities": 5,
            "dataset_path": str(SEED),
            "provider": "deterministic",
            "max_cost_usd": 0,
            "allow_synthetic": True,
        },
    )
    assert created.status_code == 200, created.text
    job_id = created.json()["id"]
    assert created.json()["status"] == "complete"
    detail = client.get(f"/api/research/jobs/{job_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["report"]["sections"]["executive_summary"]
    pdf = client.get(f"/api/research/jobs/{job_id}/report.pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"
    skill = client.post(
        "/api/skills/market-discovery/run",
        headers=headers,
        json={
            "payload": {
                "location": "San Jose, CA",
                "radius_miles": 15,
                "industry": "any",
                "dataset_path": str(SEED),
                "allow_synthetic": True,
            }
        },
    )
    assert skill.status_code == 200, skill.text
    assert skill.json()["status"] == "ok"
    other = register(client, "other-research@example.com", "Other Research Org")
    denied = client.get(f"/api/research/jobs/{job_id}", headers=auth_header(other["access_token"]))
    assert denied.status_code == 404
