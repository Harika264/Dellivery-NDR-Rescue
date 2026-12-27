from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user, require_admin
from app.brand import BrandSettings, get_brand_settings, save_brand_settings
from app.database import get_db
from app.models import BrandConfig, Shipment, User

router = APIRouter(prefix="/api/brands", tags=["brand-settings"])


@router.get("")
def list_brands(_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[str]:
    names = {b for (b,) in db.query(Shipment.brand).distinct()} | {b for (b,) in db.query(BrandConfig.brand)}
    return sorted(names)


@router.get("/{brand}", response_model=BrandSettings)
def read_brand(brand: str, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return get_brand_settings(db, brand)


@router.put("/{brand}", response_model=BrandSettings)
def write_brand(brand: str, body: BrandSettings, _user: User = Depends(require_admin), db: Session = Depends(get_db)):
    save_brand_settings(db, brand, body)
    return body
