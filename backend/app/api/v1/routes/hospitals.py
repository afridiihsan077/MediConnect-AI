"""Hospital management and public search routes (Phase 2)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, require_roles
from app.db.session import get_db
from app.models.audit import ACTION_HOSPITAL_APPROVE, ACTION_HOSPITAL_REJECT, record_audit
from app.models.doctor import Doctor, DoctorSpecialty
from app.models.hospital import Hospital
from app.models.user import User, UserRole
from app.schemas.hospital import HospitalCreate, HospitalRead, HospitalStatusUpdate

router = APIRouter(prefix="/hospitals", tags=["hospitals"])

is_super_admin = require_roles()  # super_admin-only (require_roles with no extra roles)


@router.post("", response_model=HospitalRead, status_code=status.HTTP_201_CREATED)
def create_hospital(payload: HospitalCreate, _admin: User = Depends(is_super_admin), db: Session = Depends(get_db)):
    """Super Admin registers a hospital (starts as pending)."""
    hospital = Hospital(**payload.model_dump())
    db.add(hospital)
    db.commit()
    db.refresh(hospital)
    return hospital


@router.get("", response_model=list[HospitalRead])
def search_hospitals(
    city: str | None = Query(default=None, max_length=80),
    area: str | None = Query(default=None, max_length=120),
    specialty_id: uuid.UUID | None = Query(default=None),
    include_pending: bool = Query(default=False),
    viewer: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Public hospital search (FR-5.2). Only approved hospitals are listed.

    include_pending=true exposes internal pending rows and is super_admin-only.
    """
    if include_pending and (viewer is None or viewer.role != UserRole.SUPER_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="include_pending requires super_admin",
        )
    stmt = select(Hospital).order_by(Hospital.name)
    if not include_pending:
        stmt = stmt.where(Hospital.approval_status == "approved")
    if city:
        stmt = stmt.where(Hospital.city.ilike(f"%{city}%"))
    if area:
        stmt = stmt.where(Hospital.area.ilike(f"%{area}%"))
    if specialty_id is not None:
        stmt = (
            stmt.join(Doctor, Doctor.hospital_id == Hospital.id)
            .where(Doctor.approval_status == "approved", Doctor.is_verified.is_(True))
            .join(DoctorSpecialty, DoctorSpecialty.doctor_id == Doctor.id)
            .where(DoctorSpecialty.specialty_id == specialty_id)
            .distinct()
        )
    return list(db.scalars(stmt))


@router.get("/{hospital_id}", response_model=HospitalRead)
def get_hospital(hospital_id: uuid.UUID, db: Session = Depends(get_db)):
    """Public hospital detail (approved hospitals only)."""
    hospital = db.get(Hospital, hospital_id)
    if hospital is None or hospital.approval_status != "approved":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")
    return hospital


@router.patch("/{hospital_id}/status", response_model=HospitalRead)
def set_hospital_status(
    hospital_id: uuid.UUID,
    payload: HospitalStatusUpdate,
    _admin: User = Depends(is_super_admin),
    db: Session = Depends(get_db),
):
    """Super Admin approves or rejects a hospital."""
    hospital = db.get(Hospital, hospital_id)
    if hospital is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found")
    hospital.approval_status = payload.approval_status
    db.commit()
    record_audit(
        db,
        ACTION_HOSPITAL_APPROVE if payload.approval_status == "approved" else ACTION_HOSPITAL_REJECT,
        actor_user_id=_admin.id, entity_type="hospital", entity_id=hospital.id,
        detail={"new_status": payload.approval_status},
    )
    db.commit()
    db.refresh(hospital)
    return hospital
