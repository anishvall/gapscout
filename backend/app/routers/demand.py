from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import DemandQuery
from app.services.analysis import evidence_for_reviews
from app.services.demand import run_demand_query

router = APIRouter(prefix="/api/demand", tags=["demand"])


@router.post("/query")
def demand_query(body: DemandQuery, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    result = run_demand_query(db, org_id=user.org_id, query=body.query, dataset_id=body.dataset_id)
    result["evidence"] = evidence_for_reviews(db, user.org_id, result.get("evidence_review_ids") or [])
    return result
