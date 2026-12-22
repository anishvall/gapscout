from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Business, Dataset, Review, User
from app.schemas import DatasetOut
from app.services.ingestion import import_records, load_synthetic_seed, parse_csv, parse_json

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def _dataset_origin(ds: Dataset) -> str:
    if ds.is_synthetic or ds.source_type == "synthetic_seed":
        return "synthetic_demo"
    return "authorized_import"


def _dataset_out(ds: Dataset) -> dict:
    return {
        "id": ds.id,
        "name": ds.name,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "record_count": ds.record_count,
        "duplicate_count": ds.duplicate_count,
        "provenance_note": ds.provenance_note,
        "license_note": ds.license_note,
        "expires_at": ds.expires_at,
        "created_at": ds.created_at,
        "data_origin": _dataset_origin(ds),
    }


@router.get("", response_model=list[DatasetOut])
def list_datasets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Dataset)
        .filter(Dataset.org_id == user.org_id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [_dataset_out(ds) for ds in rows]


@router.post("/import", response_model=DatasetOut)
async def import_dataset(
    file: UploadFile = File(...),
    name: str | None = Form(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    filename = (file.filename or "upload").lower()
    try:
        if filename.endswith(".json"):
            records = parse_json(raw)
            source_type = "json"
        elif filename.endswith(".csv"):
            records = parse_csv(raw)
            source_type = "csv"
        else:
            # sniff
            stripped = raw.lstrip()
            if stripped.startswith(b"[") or stripped.startswith(b"{"):
                records = parse_json(raw)
                source_type = "json"
            else:
                records = parse_csv(raw)
                source_type = "csv"
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}") from exc
    if not records:
        raise HTTPException(status_code=400, detail="No records found in file")
    dataset = import_records(
        db,
        org_id=user.org_id,
        records=records,
        name=name or file.filename or "Imported dataset",
        source_type=source_type,
        is_synthetic=False,
        provenance_note="User-authorized CSV/JSON import. Records are isolated to the importing organization.",
    )
    return _dataset_out(dataset)


@router.post("/load-demo", response_model=DatasetOut)
def load_demo(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = (
        db.query(Dataset)
        .filter(Dataset.org_id == user.org_id, Dataset.source_type == "synthetic_seed")
        .first()
    )
    if existing:
        return _dataset_out(existing)
    try:
        return _dataset_out(load_synthetic_seed(db, user.org_id))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == user.org_id).first()
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    businesses = db.query(Business).filter(Business.dataset_id == ds.id, Business.org_id == user.org_id).count()
    return {
        "id": ds.id,
        "name": ds.name,
        "source_type": ds.source_type,
        "is_synthetic": ds.is_synthetic,
        "record_count": ds.record_count,
        "duplicate_count": ds.duplicate_count,
        "provenance_note": ds.provenance_note,
        "license_note": ds.license_note,
        "expires_at": ds.expires_at,
        "created_at": ds.created_at,
        "business_count": businesses,
        "disclaimer": ds.provenance_note if ds.is_synthetic else None,
        "data_origin": _dataset_origin(ds),
    }


@router.get("/{dataset_id}/businesses")
def list_businesses(
    dataset_id: str,
    city: str | None = None,
    industry: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.org_id == user.org_id).first()
    if ds is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    q = db.query(Business).filter(Business.dataset_id == dataset_id, Business.org_id == user.org_id)
    if city:
        q = q.filter(Business.city == city)
    if industry and industry != "any":
        q = q.filter(Business.industry == industry)
    rows = q.order_by(Business.city, Business.name).all()
    return [
        {
            "id": b.id,
            "name": b.name,
            "industry": b.industry,
            "city": b.city,
            "zip_code": b.zip_code,
            "lat": b.lat,
            "lng": b.lng,
            "is_synthetic": b.is_synthetic,
            "data_origin": "synthetic_demo" if b.is_synthetic else "authorized_import",
        }
        for b in rows
    ]


@router.get("/{dataset_id}/reviews/{review_id}")
def get_review(
    dataset_id: str,
    review_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = (
        db.query(Review)
        .filter(Review.id == review_id, Review.dataset_id == dataset_id, Review.org_id == user.org_id)
        .first()
    )
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"id": review.id, "text": review.text, "is_synthetic": review.is_synthetic}
