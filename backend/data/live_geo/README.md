# Live geographic snapshot

This directory holds a verified cache of commercially permissible public data
fetched on 2026-12-22. Every record is tagged `data_origin: real_public`.

These files are **not** consumer reviews and must never be mixed with the
synthetic demonstration review seed.

Refresh from live public endpoints:

```bash
cd backend
PYTHONPATH=. python scripts/fetch_live_geo.py
```

The Census Data API now requires a free key. This snapshot uses keyless Census
bulk summary files, TIGERweb GeoJSON, Gazetteer files, CBP/ZBP CSVs, and
Overture Maps public GeoParquet. No paid API is required.

See `manifest.json` for vintages, licenses, attribution, record counts, and
exact source URLs.
