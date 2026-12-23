"""Doctor management routes (Phase 2) with hospital data isolation.

Isolation rule (docs/04 §6): hospital_staff can only manage doctors inside their
own hospital, derived from their hospital_staff row — not from client input.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user, get_optional_user, require_roles
from app.core.security import hash_password
from app.db.session import get_db
from app.models.audit import ACTION_DOCTOR_APPROVE, ACTION_DOCTOR_REJECT, record_audit
from app.models.doctor import Doctor, DoctorSpecialty, Specialty
from app.models.hospital import Hospital, HospitalStaff
from app.models.user import User, UserRole
from app.schemas.hospital import DoctorCreate, DoctorRead, DoctorStatusUpdate, DoctorUpdate

router = APIRouter(prefix="/doctors", tags=["doctors"])

is_super_admin = require_roles()


def _staff_hospital_id(db: Session, user: User) -> uuid.UUID:
    row = db.scalar(select(HospitalStaff).where(HospitalStaff.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not linked to a hospital")
    return row.hospital_id


def _load_doctor(db: Session, doctor_id: uuid.UUID) -> Doctor:
    doctor = db.scalar(
        select(Doctor)
        .where(Doctor.id == doctor_id)
        .options(selectinload(Doctor.specialties).selectinload(DoctorSpecialty.specialty))
    )
    if doctor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    return doctor


def _resolve_specialties(db: Session, payload: DoctorCreate) -> list[DoctorSpecialty]:
    links: list[DoctorSpecialty] = []
    seen: set[uuid.UUID] = set()
    for sid in payload.specialty_ids:
        if sid in seen:
            continue
        seen.add(sid)
        specialty = db.get(Specialty, sid)
        if specialty is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown specialty: {sid}")
        links.append(
            DoctorSpecialty(
                specialty_id=sid,
                is_primary=(payload.primary_specialty_id == sid),
            )
        )
    if payload.primary_specialty_id is not None and payload.primary_specialty_id not in seen:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="primary_specialty_id must also be listed in specialty_ids",
        )
    return links


@router.post("", response_model=DoctorRead, status_code=status.HTTP_201_CREATED)
def create_doctor(payload: DoctorCreate, staff: User = Depends(require_roles("hospital_staff")), db: Session = Depends(get_db)):
    """Hospital Staff adds a doctor inside their own hospital (profile starts pending)."""
    email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    doctor_user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.DOCTOR,
    )
    db.add(doctor_user)
    db.flush()

    doctor = Doctor(
        user_id=doctor_user.id,
        hospital_id=_staff_hospital_id(db, staff),
        full_name=payload.full_name,
        qualification_text=payload.qualification_text,
        years_experience=payload.years_experience,
        consultation_fee=payload.consultation_fee,
        room_number=payload.room_number,
        bio=payload.bio,
        specialties=_resolve_specialties(db, payload),
    )
    db.add(doctor)
    db.commit()
    db.refresh(doctor)
    return _load_doctor(db, doctor.id)


@router.get("", response_model=list[DoctorRead])
def list_doctors(
    hospital_id: uuid.UUID | None = Query(default=None),
    specialty_id: uuid.UUID | None = Query(default=None),
    city: str | None = Query(default=None, max_length=80),
    staff: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Doctor listing (FR-3.1). Public sees approved AND PMDC-verified doctors; hospital staff sees their own hospital's doctors."""
    stmt = select(Doctor).options(selectinload(Doctor.specialties).selectinload(DoctorSpecialty.specialty))

    if staff is not None and staff.role == UserRole.HOSPITAL_STAFF:
        stmt = stmt.where(Doctor.hospital_id == _staff_hospital_id(db, staff))
    else:
        stmt = stmt.where(Doctor.approval_status == "approved", Doctor.is_verified.is_(True))
        if hospital_id is not None:
            stmt = stmt.where(Doctor.hospital_id == hospital_id)
        if city is not None:
            stmt = stmt.join(Hospital, Hospital.id == Doctor.hospital_id).where(Hospital.city.ilike(f"%{city}%"))
    if specialty_id is not None:
        stmt = stmt.join(DoctorSpecialty, DoctorSpecialty.doctor_id == Doctor.id).where(
            DoctorSpecialty.specialty_id == specialty_id
        )

    return list(db.scalars(stmt.distinct()))


@router.get("/{doctor_id}", response_model=DoctorRead)
def get_doctor(doctor_id: uuid.UUID, staff: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    doctor = _load_doctor(db, doctor_id)
    if staff is not None and staff.role == UserRole.HOSPITAL_STAFF:
        if doctor.hospital_id != _staff_hospital_id(db, staff):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    elif doctor.approval_status != "approved" or not doctor.is_verified:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    return doctor


@router.patch("/{doctor_id}", response_model=DoctorRead)
def update_doctor(
    doctor_id: uuid.UUID,
    payload: DoctorUpdate,
    staff: User = Depends(require_roles("hospital_staff")),
    db: Session = Depends(get_db),
):
    """Hospital Staff updates a doctor profile in their own hospital."""
    doctor = _load_doctor(db, doctor_id)
    if doctor.hospital_id != _staff_hospital_id(db, staff):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(doctor, field, value)
    db.commit()
    return _load_doctor(db, doctor_id)


@router.patch("/{doctor_id}/status", response_model=DoctorRead)
def set_doctor_status(
    doctor_id: uuid.UUID,
    payload: DoctorStatusUpdate,
    _admin: User = Depends(is_super_admin),
    db: Session = Depends(get_db),
):
    """Super Admin approves/rejects a doctor.

    Approval is NOT PM&DC verification: is_verified is set only by the
    verified-data import after a PM&DC check, so an unverified doctor
    cannot be approved into public visibility.
    """
    doctor = _load_doctor(db, doctor_id)
    if payload.approval_status == "approved" and not doctor.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Doctor is not PM&DC-verified; approval cannot mark them verified",
        )
    doctor.approval_status = payload.approval_status
    db.commit()
    record_audit(
        db,
        ACTION_DOCTOR_APPROVE if payload.approval_status == "approved" else ACTION_DOCTOR_REJECT,
        actor_user_id=_admin.id, entity_type="doctor", entity_id=doctor.id,
        hospital_id=doctor.hospital_id, detail={"new_status": payload.approval_status},
    )
    db.commit()
    return _load_doctor(db, doctor_id)
