from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.geo_live.snapshot import SnapshotMissing, clear_snapshot_cache
from app.models import User
from app.services.geo_intel import (
    boundaries_payload,
    geographic_status,
    get_market,
    list_competitors,
    list_markets,
    persist_snapshot,
)

router = APIRouter(prefix="/api/geo", tags=["geo"])


def _missing(exc: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail=str(exc))


@router.get("/status")
def geo_status(_user: User = Depends(get_current_user)):
    return geographic_status()


@router.get("/markets")
def geo_markets(_user: User = Depends(get_current_user)):
    try:
        return list_markets()
    except SnapshotMissing as exc:
        raise _missing(exc) from exc


@router.get("/markets/{city}")
def geo_market(city: str, zip_code: str | None = None, _user: User = Depends(get_current_user)):
    try:
        return get_market(city=city, zip_code=zip_code)
    except SnapshotMissing as exc:
        raise _missing(exc) from exc
    except (KeyError, StopIteration) as exc:
        raise HTTPException(status_code=404, detail=f"Market not found: {city}") from exc


@router.get("/competitors")
def geo_competitors(
    city: str | None = None,
    zip_code: str | None = None,
    industry: str | None = None,
    limit: int = Query(400, ge=1, le=2000),
    _user: User = Depends(get_current_user),
):
    try:
        return list_competitors(city=city, zip_code=zip_code, industry=industry, limit=limit)
    except SnapshotMissing as exc:
        raise _missing(exc) from exc


@router.get("/boundaries")
def geo_boundaries(include_zips: bool = True, _user: User = Depends(get_current_user)):
    try:
        return boundaries_payload(include_zips=include_zips)
    except SnapshotMissing as exc:
        raise _missing(exc) from exc


@router.post("/refresh")
def geo_refresh_from_snapshot(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Reload the cached public snapshot into geo_* tables. Live download is CLI-only."""
    clear_snapshot_cache()
    try:
        row = persist_snapshot(db)
    except SnapshotMissing as exc:
        raise _missing(exc) from exc
    if row is None:
        raise HTTPException(status_code=503, detail="Live geo snapshot is not available")
    return {
        "ok": True,
        "snapshot_id": row.snapshot_id,
        "data_origin": row.data_origin,
        "retrieved_at": row.retrieved_at,
        "record_counts": row.record_counts,
        "note": "Reloaded the verified local snapshot. Run scripts/fetch_live_geo.py to download fresh public files.",
        "requested_by": user.id,
    }
