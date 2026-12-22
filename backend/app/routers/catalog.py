from fastapi import APIRouter, Depends

from app.deps import get_current_user
from app.geo import catalog_payload
from app.models import User

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("")
def catalog(_user: User = Depends(get_current_user)) -> dict:
    return catalog_payload()


@router.get("/public")
def catalog_public() -> dict:
    return catalog_payload()
