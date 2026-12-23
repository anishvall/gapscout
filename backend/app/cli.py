"""GapScout command-line interface for research skills and assignments."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.demand.snapshot import real_demand_snapshot_path, snapshot_available
from app.engine.dataset import default_dataset_path
from app.engine.reports import render_research_report
from app.orchestration.orchestrator import ResearchOrchestrator
from app.orchestration.roles import RESEARCH_ROLES
from app.orchestration.scheduler import scheduler_status
from app.orchestration.store import ResearchStore
from app.skills.registry import SKILL_NAMES, execute_skill, list_skills


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data if isinstance(data, str) else json.dumps(data, indent=2) + "\n", encoding="utf-8")


def cmd_research(args: argparse.Namespace) -> int:
    if args.dataset is not None:
        dataset = args.dataset
    elif args.allow_synthetic:
        dataset = str(default_dataset_path())
    elif snapshot_available():
        from app.engine.market import parse_location

        try:
            resolved = parse_location(args.location)
        except Exception:
            resolved = {}
        dataset = str(real_demand_snapshot_path()) if resolved.get("city") == "San Jose" else str(default_dataset_path())
    else:
        dataset = str(default_dataset_path())
    request = {
        "location": args.location,
        "radius_miles": args.radius,
        "industry": args.industry,
        "budget": args.budget,
        "opportunities": args.opportunities,
        "dataset_path": dataset,
        "provider": args.provider,
        "max_cost_usd": args.max_cost,
        "max_retries": args.max_retries,
        "max_iterations": args.max_iterations,
        "timeout_seconds": args.timeout,
        "output": args.output,
        "use_cache": not args.no_cache,
        "allow_synthetic": bool(args.allow_synthetic),
        "allow_unknown": bool(args.allow_unknown),
        "allow_unverified_public": bool(args.allow_unverified_public),
    }
    store = ResearchStore(args.job_db) if args.job_db else ResearchStore()
    job = ResearchOrchestrator(store).submit(request, run=True)
    if job["status"] != "complete":
        sys.stderr.write(json.dumps({"status": job["status"], "error": job.get("error"), "id": job["id"]}, indent=2) + "\n")
        return 1
    out_dir = Path(args.out_dir)
    stem = args.out_stem or "gapscout-research"
    result = job["result"]
    payload = render_research_report(result, fmt="json")
    markdown = render_research_report(result, fmt="md")
    html = render_research_report(result, fmt="html")
    pdf = render_research_report(result, fmt="pdf")
    _write(out_dir / f"{stem}.json", payload)
    _write(out_dir / f"{stem}.md", markdown)
    _write(out_dir / f"{stem}.html", html)
    _write(out_dir / f"{stem}.pdf", pdf)
    summary = {
        "job_id": job["id"],
        "status": job["status"],
        "cost_usd": job["cost_usd"],
        "provider": request["provider"],
        "data_origin": (result.get("market") or {}).get("data_origin"),
        "sample_size": (result.get("market") or {}).get("sample_size"),
        "review_sample_size": (result.get("market") or {}).get("review_sample_size", (result.get("market") or {}).get("sample_size")),
        "synthetic_records": (result.get("market") or {}).get("synthetic_records", (result.get("market") or {}).get("origin_counts", {}).get("synthetic_demo", 0)),
        "real_public_evidence_count": (result.get("market") or {}).get("real_public_evidence_count"),
        "ranking_eligibility": (result.get("market") or {}).get("ranking_eligibility"),
        "data_coverage": (result.get("market") or {}).get("data_coverage"),
        "allow_synthetic": bool(request.get("allow_synthetic")),
        "allow_unknown": bool(request.get("allow_unknown")),
        "excluded_synthetic": (result.get("market") or {}).get("excluded_synthetic"),
        "excluded_synthetic_commercial": (result.get("market") or {}).get("excluded_synthetic_commercial"),
        "excluded_unknown_commercial": (result.get("market") or {}).get("excluded_unknown_commercial"),
        "excluded_missing_commercial_rights": (result.get("market") or {}).get("excluded_missing_commercial_rights"),
        "pre_filter_data_origin": (result.get("market") or {}).get("pre_filter_data_origin"),
        "retained_data_origin": (result.get("market") or {}).get("retained_data_origin"),
        "warnings": (result.get("market") or {}).get("warnings"),
        "outputs": {
            "json": str(out_dir / f"{stem}.json"),
            "md": str(out_dir / f"{stem}.md"),
            "html": str(out_dir / f"{stem}.html"),
            "pdf": str(out_dir / f"{stem}.pdf"),
        },
        "pdf_magic": pdf[:4].decode("latin1"),
        "sections": list((payload.get("sections") or {}).keys()),
    }
    sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    if args.output == "pdf":
        sys.stdout.write(f"PDF written to {out_dir / f'{stem}.pdf'}\n")
    elif args.output in {"md", "markdown"}:
        sys.stdout.write(markdown)
    elif args.output == "html":
        sys.stdout.write(html)
    return 0


def cmd_skill(args: argparse.Namespace) -> int:
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    result = execute_skill(args.name, payload)
    text = json.dumps(result, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0 if result.get("status") == "ok" else 1


def cmd_jobs(args: argparse.Namespace) -> int:
    store = ResearchStore(args.job_db) if args.job_db else ResearchStore()
    if args.job_id:
        job = store.get_job(args.job_id)
        if job is None:
            sys.stderr.write("job not found\n")
            return 1
        job["logs"] = store.logs(args.job_id)
        sys.stdout.write(json.dumps(job, indent=2, default=str) + "\n")
        return 0
    sys.stdout.write(json.dumps(store.list_jobs(), indent=2, default=str) + "\n")
    return 0


def cmd_roles(_args: argparse.Namespace) -> int:
    sys.stdout.write(json.dumps(RESEARCH_ROLES, indent=2) + "\n")
    return 0


def cmd_skills(_args: argparse.Namespace) -> int:
    sys.stdout.write(json.dumps(list_skills(), indent=2) + "\n")
    return 0


def cmd_schedule(_args: argparse.Namespace) -> int:
    sys.stdout.write(json.dumps(scheduler_status(), indent=2) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gapscout", description="GapScout research CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    research = sub.add_parser("research", help="Run an end-to-end market research assignment")
    research.add_argument("--location", required=True)
    research.add_argument("--radius", type=float, default=15)
    research.add_argument("--industry", default="any")
    research.add_argument("--budget", type=float, default=None)
    research.add_argument("--opportunities", type=int, default=5)
    research.add_argument("--output", choices=["pdf", "md", "json", "html", "markdown"], default="pdf")
    research.add_argument("--dataset", default=None)
    research.add_argument("--provider", default="deterministic")
    research.add_argument("--max-cost", dest="max_cost", type=float, default=0.0)
    research.add_argument("--max-retries", dest="max_retries", type=int, default=2)
    research.add_argument("--max-iterations", dest="max_iterations", type=int, default=12)
    research.add_argument("--timeout", dest="timeout", type=float, default=None)
    research.add_argument("--allow-synthetic", dest="allow_synthetic", action="store_true")
    research.add_argument("--allow-unknown", dest="allow_unknown", action="store_true")
    research.add_argument("--allow-unverified-public", dest="allow_unverified_public", action="store_true")
    research.add_argument("--out-dir", default=".")
    research.add_argument("--out-stem", default="gapscout-research")
    research.add_argument("--job-db", default=None)
    research.add_argument("--no-cache", action="store_true")
    research.set_defaults(func=cmd_research)

    skill = sub.add_parser("skill", help="Run one research skill")
    skill.add_argument("name", choices=SKILL_NAMES)
    skill.add_argument("--input", required=True)
    skill.add_argument("--output", default=None)
    skill.set_defaults(func=cmd_skill)

    jobs = sub.add_parser("jobs", help="List or inspect persistent research jobs")
    jobs.add_argument("job_id", nargs="?")
    jobs.add_argument("--job-db", default=None)
    jobs.set_defaults(func=cmd_jobs)

    roles = sub.add_parser("roles", help="List operational research roles")
    roles.set_defaults(func=cmd_roles)

    skills = sub.add_parser("skills", help="List reusable research skills")
    skills.set_defaults(func=cmd_skills)

    schedule = sub.add_parser("schedule", help="Show scheduler status (disabled by default)")
    schedule.set_defaults(func=cmd_schedule)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
