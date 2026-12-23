from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import DemandQuery
from app.services.analysis import evidence_for_reviews
from app.demand.snapshot import load_real_demand_snapshot, snapshot_available
from app.services.demand import run_demand_query

router = APIRouter(prefix="/api/demand", tags=["demand"])


@router.get("/real-public/san-jose")
def san_jose_real_demand(user: User = Depends(get_current_user)):
    if not snapshot_available():
        return {"available": False, "reason": "San Jose real-demand snapshot is missing."}
    snapshot = load_real_demand_snapshot()
    dataset = snapshot.get("dataset") or {}
    return {
        "available": True,
        "data_origin": dataset.get("data_origin"),
        "commercial_rights": dataset.get("commercial_rights"),
        "retrieved_at": dataset.get("retrieved_at"),
        "snapshot_id": dataset.get("snapshot_id"),
        "sources": snapshot.get("sources") or [],
        "civic_311_row_count": (snapshot.get("civic_311") or {}).get("row_count"),
        "permit_row_count": (snapshot.get("building_permits") or {}).get("row_count"),
        "website_audit_summary": snapshot.get("website_audit_summary"),
        "cost_usd": 0.0,
        "total_source_records_scanned": int((snapshot.get("civic_311") or {}).get("row_count") or 0)
        + int((snapshot.get("building_permits") or {}).get("row_count") or 0)
        + len(snapshot.get("website_audits") or []),
        "aggregate_statistics_count": len((snapshot.get("civic_311") or {}).get("by_service_type") or [])
        + len((snapshot.get("building_permits") or {}).get("by_permit_type") or [])
        + int((snapshot.get("bfs_california") or {}).get("row_count") or 0),
        "retained_evidence_records": len((snapshot.get("civic_311") or {}).get("sample_records") or [])
        + len(snapshot.get("website_audits") or []),
        "geographically_matched_evidence": None,
        "commercially_eligible_evidence": None,
        "coverage_note": "Geographic matching and commercial eligibility are computed for a specific research query.",
    }


@router.post("/query")
def demand_query(body: DemandQuery, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = run_demand_query(db, org_id=user.org_id, query=body.query, dataset_id=body.dataset_id)
    result["evidence"] = evidence_for_reviews(db, user.org_id, result.get("evidence_review_ids") or [])
    return result
