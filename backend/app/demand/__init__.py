"""Real consumer-demand intelligence adapters for commercially permissible public data.

Civic records, public website availability signals, and first-party intake stay
separate from customer reviews and from Scoring v2 transaction tiers.
"""

from app.demand.snapshot import load_real_demand_snapshot, real_demand_snapshot_path

__all__ = ["load_real_demand_snapshot", "real_demand_snapshot_path"]
