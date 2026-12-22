# Testing

## Backend

```bash
cd backend
source .venv/bin/activate
pytest -q
PYTHONPATH=. python scripts/evaluate_classifier.py
```

Coverage includes auth, tenant isolation, CSV/JSON import, ≥1,000-record synthetic ingest, deduplication, NLP classification, opportunity scoring, evidence traceability, competitor comparison, saved analyses, report export, provider stubs, and default dataset selection.

Scoring v2 regression coverage lives in `backend/tests/test_scoring_v2.py` and includes the 4× volume-invariance case, overlapping-signal deduplication, comparable calendar-period growth, missing timestamp/geo confidence penalties, unavailable metrics, interest vs purchasing-demand separation, profitability exclusion, explanations, and v1-vs-v2 comparison.

## Frontend

```bash
cd frontend
npx tsc --noEmit
npm run build
```

## Evaluation

`backend/scripts/evaluate_classifier.py` measures precision, recall, false-positive rate, and accuracy on `backend/data/holdout_labeled.json`. Results are written to `backend/data/evaluation_results.json` (gitignored) and summarized in `VALIDATION.md`.

Never report unmeasured metrics.
