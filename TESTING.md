# Testing

## Backend

```bash
cd backend
source .venv/bin/activate
pytest -q
PYTHONPATH=. python scripts/evaluate_classifier.py
PYTHONPATH=.:.. python -m app.cli research --location "San Jose, CA" --radius 15 --industry any --budget 100000 --opportunities 5 --output pdf --out-dir /tmp/gapscout-report
```

Coverage includes auth, tenant isolation, CSV/JSON import, ≥1,000-record synthetic ingest, deduplication, NLP classification, opportunity scoring, evidence traceability, competitor comparison, saved analyses, report export, provider stubs, default dataset selection, live geo licensing/attribution, density and per-10k formulas, and real-vs-synthetic separation.

Scoring v2 regression coverage lives in `backend/tests/test_scoring_v2.py` and includes the 4× volume-invariance case, overlapping-signal deduplication, comparable calendar-period growth, missing timestamp/geo confidence penalties, unavailable metrics, interest vs purchasing-demand separation, profitability exclusion, explanations, and v1-vs-v2 comparison.
Coverage includes auth, tenant isolation, CSV/JSON import, ≥1,000-record synthetic ingest, deduplication, NLP classification, opportunity scoring, evidence traceability, competitor comparison, saved analyses, report export, provider stubs, default dataset selection, the ten research skills, orchestration guardrails, the research CLI, and research-job API tenant checks.

## Frontend

```bash
cd frontend
npx tsc --noEmit
npm run build
```

## Evaluation

`backend/scripts/evaluate_classifier.py` measures precision, recall, false-positive rate, and accuracy on `backend/data/holdout_labeled.json`. Results are written to `backend/data/evaluation_results.json` (gitignored) and summarized in `VALIDATION.md`.

Never report unmeasured metrics.
