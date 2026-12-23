"""Coordinate research skills through specialized roles with a small DAG."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from app.engine.errors import GuardrailError
from app.engine.guardrails import first_present, resolve_guardrails
from app.engine.market import prepare_market
from app.engine.reports import render_research_report
from app.engine.serialize import json_safe
from app.orchestration.providers import get_research_provider
from app.orchestration.roles import RESEARCH_ROLES, TASK_GRAPH, capability_matrix
from app.orchestration.scheduler import scheduler_status
from app.orchestration.store import ResearchStore
from app.skills.registry import execute_skill


def _dataset_identity(dataset_path: str | None) -> dict[str, Any] | None:
    if not dataset_path:
        return None
    path = Path(dataset_path)
    if not path.exists():
        return {"path": dataset_path, "missing": True}
    stat = path.stat()
    return {"path": str(path), "mtime_ns": stat.st_mtime_ns, "size": stat.st_size}


def _cache_key(request: dict[str, Any], dataset_path: str | None) -> str:
    raw = json.dumps(
        {
            "location": request.get("location"),
            "radius": first_present(request, "radius_miles", "radius"),
            "industry": request.get("industry"),
            "budget": request.get("budget"),
            "dataset": dataset_path,
            "dataset_identity": _dataset_identity(dataset_path),
            "opportunities": request.get("opportunities"),
            "allow_synthetic": bool(request.get("allow_synthetic")),
            "allow_unknown": bool(request.get("allow_unknown")),
            "allow_unverified_public": bool(request.get("allow_unverified_public")),
            "org_id": request.get("org_id"),
            "consumer_feedback_count": len(request.get("consumer_feedback") or []),
            "consumer_feedback": [
                {
                    "content_hash": row.get("content_hash") or row.get("id"),
                    "industry": row.get("industry") or row.get("category"),
                    "commercial_rights": row.get("commercial_rights"),
                    "commercially_eligible": row.get("commercially_eligible"),
                    "rating": row.get("rating"),
                    "city": row.get("city"),
                    "postal_code": row.get("postal_code") or row.get("zip_code"),
                    "lat": row.get("lat") if row.get("lat") is not None else row.get("latitude"),
                    "lng": row.get("lng") if row.get("lng") is not None else row.get("longitude"),
                    "text": row.get("text") or row.get("review_text"),
                    "verified_transaction": row.get("verified_transaction"),
                    "evidence_class": row.get("evidence_class"),
                }
                for row in (request.get("consumer_feedback") or [])
                if isinstance(row, dict)
            ],
        },
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ResearchOrchestrator:
    def __init__(self, store: ResearchStore | None = None) -> None:
        self.store = store if store is not None else ResearchStore()

    def submit(self, request: dict[str, Any], *, run: bool = True) -> dict[str, Any]:
        job = self.store.create_job(request)
        if run:
            return self.run_job(job["id"])
        return job

    def approve(self, job_id: str) -> dict[str, Any]:
        job = self._require(job_id)
        state = job["state"]
        state["approval"]["granted"] = True
        self.store.update_job(job_id, status="queued", state=state)
        self.store.log(job_id, "info", "human_approval_granted", {})
        return self.run_job(job_id)

    def run_job(self, job_id: str) -> dict[str, Any]:
        job = self._require(job_id)
        request = dict(job["request"])
        state = job["state"]
        try:
            guards = resolve_guardrails(request)
        except GuardrailError as exc:
            self.store.update_job(job_id, status="failed", error=exc.message, state=state)
            self.store.log(job_id, "error", "invalid_guardrail", exc.as_dict())
            return self._require(job_id)

        max_cost = float(guards["max_cost_usd"])
        max_iterations = int(guards["max_iterations"])
        retry_limit = int(guards["max_retries"])
        provider_name = request.get("provider") if request.get("provider") is not None else "deterministic"
        provider = get_research_provider(provider_name)

        approval_reasons = []
        if provider.remote:
            approval_reasons.append("paid_or_remote_provider")
        if request.get("schedule"):
            approval_reasons.append("scheduled_execution")
        if max_cost > 0:
            approval_reasons.append("positive_spending_limit")

        if approval_reasons and not state.get("approval", {}).get("granted"):
            state["approval"] = {"required": True, "granted": False, "reasons": approval_reasons}
            updated = self.store.update_job(job_id, status="awaiting_approval", state=state)
            self.store.log(job_id, "warning", "awaiting_human_approval", {"reasons": approval_reasons})
            return updated

        if request.get("schedule"):
            sched = scheduler_status()
            if not sched["enabled"]:
                err = "Scheduled execution is disabled without founder authorization."
                self.store.update_job(job_id, status="failed", error=err)
                self.store.log(job_id, "error", "schedule_blocked", sched)
                return self._require(job_id)

        self.store.update_job(job_id, status="running")
        try:
            if provider.remote:
                provider.interpret("research assignment", max_cost_usd=max_cost)
            dataset_path = first_present(request, "dataset_path", "dataset")
            market_payload = {
                "location": request.get("location") if request.get("location") is not None else "San Jose, CA",
                "radius_miles": guards["radius_miles"],
                "industry": request.get("industry") if request.get("industry") is not None else "any",
                "budget": guards["budget"],
                "opportunities": guards["opportunities"],
                "dataset_path": dataset_path,
                "reviews": request.get("reviews"),
                "provider": "deterministic",
                "allow_synthetic": bool(request.get("allow_synthetic")),
                "allow_unknown": bool(request.get("allow_unknown")),
                "allow_unverified_public": bool(request.get("allow_unverified_public")),
                "consumer_feedback": request.get("consumer_feedback") or [],
            }
            cache_key = _cache_key(request, dataset_path)
            use_cache = request.get("use_cache")
            if use_cache is None:
                use_cache = True
            cached = self.store.cache_get(cache_key) if use_cache else None
            if cached:
                market = cached["payload"]
                self.store.log(job_id, "info", "cache_hit", {"cache_key": cache_key, "data_origin": cached["data_origin"]})
            else:
                market = json_safe(prepare_market(market_payload))
                self.store.cache_put(
                    cache_key,
                    market,
                    market.get("licensing") if market.get("licensing") is not None else {},
                    market.get("data_origin") if market.get("data_origin") is not None else "unknown",
                )
                self.store.log(job_id, "info", "market_prepared", {"sample_size": market.get("sample_size")})

            outputs: dict[str, Any] = dict(state.get("outputs") or {})
            completed = set(state.get("completed_tasks") or [])
            remaining = [task for task in TASK_GRAPH if task["id"] not in completed]
            iterations = int(state.get("iterations") or 0)

            while remaining:
                iterations += 1
                if iterations > max_iterations:
                    raise GuardrailError("max_iterations", f"Job exceeded max iterations ({max_iterations}).")
                ready = [task for task in remaining if all(dep in completed for dep in task["depends_on"])]
                if not ready:
                    raise GuardrailError("unsatisfiable_dag", "No runnable tasks remain; dependency cycle or missing predecessor.")
                parallel = [task for task in ready if task["id"] in {"demand", "compete", "geo"}]
                serial = [task for task in ready if task not in parallel]
                batch = parallel if parallel else serial[:1]
                results = self._run_batch(
                    job_id,
                    batch,
                    market_payload,
                    market,
                    outputs,
                    retry_limit,
                    state,
                )
                for task, output in results:
                    if output.get("status") != "ok":
                        raise GuardrailError(
                            "skill_failed",
                            f"Skill {task['skill']} failed.",
                            details={"errors": output.get("errors")},
                        )
                    outputs[task["skill"]] = output
                    completed.add(task["id"])
                    self.store.log(
                        job_id,
                        "info",
                        "task_complete",
                        {"task": task["id"], "role": task["role"], "skill": task["skill"]},
                    )
                remaining = [task for task in TASK_GRAPH if task["id"] not in completed]
                state.update(
                    {
                        "completed_tasks": sorted(completed),
                        "outputs": outputs,
                        "iterations": iterations,
                    }
                )
                self.store.update_job(job_id, state=state, cost_usd=0.0)

            report_output = outputs.get("report-generation") or {}
            report = (report_output.get("result") or {}).get("report")
            research = {
                "job_id": job_id,
                "query": market.get("query"),
                "market": market,
                "roles": RESEARCH_ROLES,
                "capability_transparency": capability_matrix(),
                "outputs": outputs,
                "report": report,
                "cost_usd": 0.0,
                "provider": provider.name,
                "scheduler": scheduler_status(),
                "guardrails": guards,
                "monitoring_baseline": {
                    "role": RESEARCH_ROLES["market_monitoring_agent"]["title"],
                    "status": "baseline_only",
                    "note": "Market Monitoring Agent recorded a baseline. Recurring jobs were not activated.",
                    "sample_size": market.get("sample_size"),
                    "data_origin": market.get("data_origin"),
                },
            }
            stored = json_safe(research)
            self.store.update_job(job_id, status="complete", state=state, result=stored, cost_usd=0.0)
            self.store.log(job_id, "info", "job_complete", {"cost_usd": 0.0, "provider": provider.name})
            return self._require(job_id)
        except Exception as exc:  # noqa: BLE001
            self.store.update_job(job_id, status="failed", error=str(exc), state=state)
            self.store.log(job_id, "error", "job_failed", {"error": str(exc)})
            return self._require(job_id)

    def _run_batch(
        self,
        job_id: str,
        batch: list[dict[str, Any]],
        market_payload: dict[str, Any],
        market: dict[str, Any],
        outputs: dict[str, Any],
        retry_limit: int,
        state: dict[str, Any],
    ) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        def _one(task: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
            retries = state.setdefault("retries", {})
            attempt = 0
            last: dict[str, Any] = {}
            max_attempts = retry_limit + 1
            while attempt < max_attempts:
                attempt += 1
                payload = {
                    **market_payload,
                    "prepared_market": market,
                    "prior_outputs": {**outputs, "prepared_market": market},
                    "job_id": job_id,
                    "cost_usd": 0.0,
                }
                last = execute_skill(task["skill"], payload)
                if last.get("status") == "ok":
                    retries[task["id"]] = attempt - 1
                    return task, last
                retries[task["id"]] = attempt
                self.store.log(
                    job_id,
                    "warning",
                    "task_retry",
                    {"task": task["id"], "attempt": attempt, "errors": last.get("errors")},
                )
            return task, last

        if len(batch) == 1:
            return [_one(batch[0])]
        out = []
        with ThreadPoolExecutor(max_workers=min(4, len(batch))) as pool:
            futures = [pool.submit(_one, task) for task in batch]
            for future in as_completed(futures):
                out.append(future.result())
        return out

    def _require(self, job_id: str) -> dict[str, Any]:
        job = self.store.get_job(job_id)
        if job is None:
            raise KeyError(f"Unknown job {job_id}")
        job["logs"] = self.store.logs(job_id)
        return job


def run_research_assignment(request: dict[str, Any], *, store: ResearchStore | None = None) -> dict[str, Any]:
    orchestrator = ResearchOrchestrator(store=store)
    job = orchestrator.submit(request, run=True)
    if job["status"] != "complete":
        return job
    fmt = request.get("output") if request.get("output") is not None else "json"
    report = render_research_report(job["result"], fmt=fmt if fmt != "pdf" else "json")
    job["rendered"] = report if fmt != "pdf" else None
    if fmt == "pdf":
        job["pdf_bytes"] = render_research_report(job["result"], fmt="pdf")
    return job
