"""Specialty catalogue routes (Phase 2)."""
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.doctor import Specialty
from app.models.user import User
from app.schemas.hospital import SpecialtyCreate, SpecialtyRead

router = APIRouter(prefix="/specialties", tags=["specialties"])

is_super_admin = require_roles()


@router.get("", response_model=list[SpecialtyRead])
def list_specialties(db: Session = Depends(get_db)):
    """Public list of active specialties (used by search and symptom analysis)."""
    return list(db.scalars(select(Specialty).where(Specialty.is_active.is_(True)).order_by(Specialty.name)))


@router.post("", response_model=SpecialtyRead, status_code=status.HTTP_201_CREATED)
def create_specialty(payload: SpecialtyCreate, _admin: User = Depends(is_super_admin), db: Session = Depends(get_db)):
    specialty = Specialty(**payload.model_dump())
    db.add(specialty)
    db.commit()
    db.refresh(specialty)
    return specialty
