# Agents and workstreams

This repository was built by a Cursor cloud agent. Subagents were used for UI walkthrough verification. Simulated roles below are workstreams, not independently running companies.

| Workstream | Responsibility | Status |
|------------|----------------|--------|
| Orchestrator | Scope, MVP priority, no public deploy | Active |
| Backend / data | Auth, ingestion, scoring, reports | Fully implemented and tested |
| Frontend | Next.js MVP workflows | Fully implemented and tested |
| QA | pytest, evaluation script, smoke tests | Active |
| Research (competitors, licensing, GTM) | Separate docs to be merged later | Planned |

Operational research roles in `backend/app/orchestration/roles.py` are deterministic coordinators over reusable skills. They are separate from software-engineering workstreams. Do not represent simulated agents as real independently running agents.
