from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.geo import normalize_city, normalize_industry, normalize_zip
from app.models import Analysis, Business, Dataset, SavedSearch, User, new_id
from app.schemas import AnalysisCreate, CompareRequest, SaveAnalysisRequest
from app.services.analysis import evidence_for_reviews, run_analysis

router = APIRouter(prefix="/api/analyses", tags=["analyses"])


def _get_owned(db: Session, user: User, analysis_id: str) -> Analysis:
    analysis = db.query(Analysis).filter(Analysis.id == analysis_id, Analysis.org_id == user.org_id).first()
    if analysis is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return analysis


@router.get("")
def list_analyses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Analysis)
        .filter(Analysis.org_id == user.org_id)
        .order_by(Analysis.created_at.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "name": a.name,
            "city": a.city,
            "industry": a.industry,
            "status": a.status,
            "saved": a.saved,
            "record_count": a.record_count,
            "created_at": a.created_at,
            "is_synthetic": bool((a.results or {}).get("is_synthetic")),
        }
        for a in rows
    ]


@router.post("")
def create_analysis(body: AnalysisCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset_id = body.dataset_id
    if dataset_id:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == user.org_id).first()
        if ds is None:
            raise HTTPException(status_code=404, detail="Dataset not found")
    else:
        ds = (
            db.query(Dataset)
            .filter(Dataset.org_id == user.org_id)
            .order_by(Dataset.record_count.desc(), Dataset.created_at.desc())
            .first()
        )
        if ds is None:
            raise HTTPException(status_code=400, detail="Import a dataset or load the synthetic demo first")
        dataset_id = ds.id

    city = normalize_city(body.city) or body.city
    industry = normalize_industry(body.industry) or body.industry or "any"
    analysis = Analysis(
        id=new_id(),
        org_id=user.org_id,
        user_id=user.id,
        dataset_id=dataset_id,
        name=body.name
        or f"{city or body.zip_code or 'Bay Area'} · {industry} · {datetime.now(timezone.utc).date()}",
        city=city,
        zip_code=normalize_zip(body.zip_code),
        radius_miles=body.radius_miles,
        industry=industry,
        budget=body.budget,
        min_earnings=body.min_earnings,
        max_employees=body.max_employees,
        saved=body.save,
        status="running",
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    analysis = run_analysis(
        db,
        analysis,
        scoring_version=body.scoring_version,
        population=body.population,
        population_source="analysis_request" if body.population else None,
    )
    if body.save:
        db.add(
            SavedSearch(
                id=new_id(),
                org_id=user.org_id,
                user_id=user.id,
                analysis_id=analysis.id,
                name=analysis.name,
            )
        )
        db.commit()
    return {"id": analysis.id, "status": analysis.status, "results": analysis.results, "name": analysis.name}


@router.get("/saved")
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(SavedSearch)
        .filter(SavedSearch.org_id == user.org_id)
        .order_by(SavedSearch.created_at.desc())
        .all()
    )
    out = []
    for s in rows:
        analysis = db.query(Analysis).filter(Analysis.id == s.analysis_id, Analysis.org_id == user.org_id).first()
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "analysis_id": s.analysis_id,
                "created_at": s.created_at,
                "city": analysis.city if analysis else None,
                "industry": analysis.industry if analysis else None,
                "record_count": analysis.record_count if analysis else 0,
                "is_synthetic": bool((analysis.results or {}).get("is_synthetic")) if analysis else False,
            }
        )
    return out


@router.get("/{analysis_id}")
def get_analysis(analysis_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    analysis = _get_owned(db, user, analysis_id)
    return {
        "id": analysis.id,
        "name": analysis.name,
        "status": analysis.status,
        "saved": analysis.saved,
        "record_count": analysis.record_count,
        "limitations": analysis.limitations,
        "results": analysis.results,
        "created_at": analysis.created_at,
        "city": analysis.city,
        "zip_code": analysis.zip_code,
        "radius_miles": analysis.radius_miles,
        "industry": analysis.industry,
        "budget": analysis.budget,
        "min_earnings": analysis.min_earnings,
        "dataset_id": analysis.dataset_id,
    }


@router.post("/{analysis_id}/save")
def save_analysis(
    analysis_id: str,
    body: SaveAnalysisRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned(db, user, analysis_id)
    analysis.saved = True
    if body.name:
        analysis.name = body.name
    existing = (
        db.query(SavedSearch)
        .filter(SavedSearch.analysis_id == analysis.id, SavedSearch.org_id == user.org_id)
        .first()
    )
    if existing is None:
        db.add(
            SavedSearch(
                id=new_id(),
                org_id=user.org_id,
                user_id=user.id,
                analysis_id=analysis.id,
                name=analysis.name,
            )
        )
    db.commit()
    return {"id": analysis.id, "saved": True, "name": analysis.name}


@router.get("/{analysis_id}/evidence")
def analysis_evidence(
    analysis_id: str,
    finding_id: str | None = None,
    review_ids: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    analysis = _get_owned(db, user, analysis_id)
    ids: list[str] = []
    if review_ids:
        ids = [x for x in review_ids.split(",") if x]
    elif finding_id:
        for finding in (analysis.results or {}).get("findings") or []:
            if finding.get("id") == finding_id:
                ids = finding.get("evidence_review_ids") or []
                break
        if not ids:
            raise HTTPException(status_code=404, detail="Finding not found")
    else:
        raise HTTPException(status_code=400, detail="Provide finding_id or review_ids")
    evidence = evidence_for_reviews(db, user.org_id, ids[:50])
    return {
        "analysis_id": analysis.id,
        "finding_id": finding_id,
        "count": len(evidence),
        "is_synthetic": bool((analysis.results or {}).get("is_synthetic")),
        "evidence": evidence,
    }


@router.post("/compare")
def compare_businesses(body: CompareRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Business).filter(Business.org_id == user.org_id, Business.id.in_(body.business_ids))
    if body.dataset_id:
        q = q.filter(Business.dataset_id == body.dataset_id)
    businesses = q.all()
    if len(businesses) < 2:
        raise HTTPException(status_code=400, detail="Select at least two businesses in your organization")
    from app.models import Review
    from sqlalchemy.orm import joinedload

    comparison = []
    for b in businesses:
        reviews = (
            db.query(Review)
            .options(joinedload(Review.classification))
            .filter(Review.business_id == b.id, Review.org_id == user.org_id)
            .all()
        )
        weakness: dict[str, int] = {}
        complaints = []
        for r in reviews:
            clf = r.classification
            if not clf:
                continue
            for w in clf.competitor_weaknesses or []:
                weakness[w.get("label") or w.get("category")] = weakness.get(w.get("label") or w.get("category"), 0) + 1
            for c in clf.complaints or []:
                complaints.append({"review_id": r.id, "label": c.get("label"), "span": c.get("span")})
        comparison.append(
            {
                "id": b.id,
                "name": b.name,
                "city": b.city,
                "industry": b.industry,
                "is_synthetic": b.is_synthetic,
                "review_count": len(reviews),
                "avg_rating": round(
                    sum(r.rating for r in reviews if r.rating is not None)
                    / max(sum(1 for r in reviews if r.rating is not None), 1),
                    2,
                ),
                "weaknesses": sorted(weakness.items(), key=lambda x: x[1], reverse=True),
                "sample_complaints": complaints[:8],
                "evidence_review_ids": [r.id for r in reviews[:15]],
            }
        )
    return {
        "businesses": comparison,
        "is_synthetic": any(b.is_synthetic for b in businesses),
        "disclaimer": "SYNTHETIC DEMONSTRATION DATA" if any(b.is_synthetic for b in businesses) else None,
    }
