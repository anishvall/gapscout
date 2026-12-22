# Testing

## Backend

```bash
cd backend
source .venv/bin/activate
pytest -q
PYTHONPATH=. python scripts/evaluate_classifier.py
```

Coverage includes auth, tenant isolation, CSV/JSON import, ≥1,000-record synthetic ingest, deduplication, NLP classification, opportunity scoring, evidence traceability, competitor comparison, saved analyses, report export, provider stubs, default dataset selection, live geo licensing/attribution, density and per-10k formulas, and real-vs-synthetic separation.

## Frontend

```bash
cd frontend
npx tsc --noEmit
npm run build
```

## Evaluation

`backend/scripts/evaluate_classifier.py` measures precision, recall, false-positive rate, and accuracy on `backend/data/holdout_labeled.json`. Results are written to `backend/data/evaluation_results.json` (gitignored) and summarized in `VALIDATION.md`.

Never report unmeasured metrics.
