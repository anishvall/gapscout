"""Live geographic market intelligence from commercially permissible public data.

This package is intentionally separate from review ingestion. Records produced
here carry ``data_origin="real_public"`` and never contain consumer reviews.
"""

from app.geo_live.licenses import DATA_ORIGIN_REAL_PUBLIC, DATA_ORIGIN_SYNTHETIC_DEMO

__all__ = ["DATA_ORIGIN_REAL_PUBLIC", "DATA_ORIGIN_SYNTHETIC_DEMO"]
