# San Jose real-demand snapshot

Verified cache of commercially permissible public demand-context and
service-availability records for San Jose, California.

These files are **not** customer reviews and must never be mixed with the
synthetic demonstration seed or with the first-party survey / authorized-review
templates in `backend/data/templates/`.

Refresh:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_real_demand_sj.py
```

See `san_jose_real_demand.json` for source URLs, retrieval timestamps, licenses,
row counts, and `robots.txt` outcomes.
