"""Booking engine with transaction protection (Phase 3, docs/04 §5).

Double-booking is prevented by two layers:
1. SELECT ... FOR UPDATE on the slot row serializes concurrent bookers.
2. UNIQUE (time_slot_id) on appointments is the database backstop.
"""
import secrets
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.audit import ACTION_APPOINTMENT_BOOK, ACTION_APPOINTMENT_CANCEL, record_audit
from app.models.doctor import Doctor
from app.models.hospital import Hospital
from app.models.scheduling import Appointment, Patient, TimeSlot
from app.models.user import User, UserRole
from app.schemas.scheduling import AppointmentCancel, AppointmentCreate, AppointmentRead, SlotRead

router = APIRouter(prefix="/appointments", tags=["appointments"])

# Slots store Peshawar wall-clock date/time (no offset), so "past" must be
# judged in Asia/Karachi — not UTC, which lags five hours behind.
LOCAL_TZ = ZoneInfo("Asia/Karachi")


def _slot_has_passed(slot: TimeSlot) -> bool:
    slot_start = datetime.combine(slot.slot_date, slot.start_time, tzinfo=LOCAL_TZ)
    return slot_start <= datetime.now(LOCAL_TZ)


def _reference_code() -> str:
    """Human-friendly booking reference, e.g. MC-7F3K9Q."""
    return f"MC-{secrets.token_hex(3).upper()}"


def _get_or_create_patient(db: Session, user: User) -> Patient:
    patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
    if patient is None:
        patient = Patient(user_id=user.id)
        db.add(patient)
        db.flush()
    return patient


def _to_read(db: Session, appointment: Appointment) -> AppointmentRead:
    """Appointment plus joined doctor/hospital/slot display fields."""
    doctor = db.get(Doctor, appointment.doctor_id)
    hospital = db.get(Hospital, appointment.hospital_id)
    slot = db.get(TimeSlot, appointment.time_slot_id)
    read = AppointmentRead.model_validate(appointment)
    read.doctor_name = doctor.full_name if doctor else None
    read.hospital_name = hospital.name if hospital else None
    if slot is not None:
        read.slot_date = slot.slot_date
        read.slot_start_time = slot.start_time
        read.slot_end_time = slot.end_time
    return read


def _slot_visible_to(user: User, slot: TimeSlot) -> bool:
    if user.role == UserRole.PATIENT:
        return slot.status == "available"
    return True


@router.get("/slots", response_model=list[SlotRead])
def list_slots(
    doctor_id: uuid.UUID = Query(),
    day: str = Query(description="ISO date YYYY-MM-DD"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Available slots for a doctor on a date (patients see only 'available')."""
    try:
        slot_date = datetime.strptime(day, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid date; use YYYY-MM-DD")

    if user.role == UserRole.PATIENT:
        doctor = db.get(Doctor, doctor_id)
        if doctor is None or doctor.approval_status != "approved" or not doctor.is_verified:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")

    stmt = (
        select(TimeSlot)
        .where(TimeSlot.doctor_id == doctor_id, TimeSlot.slot_date == slot_date)
        .order_by(TimeSlot.start_time)
    )
    slots = list(db.scalars(stmt))
    if user.role == UserRole.PATIENT:
        slots = [s for s in slots if s.status == "available" and not _slot_has_passed(s)]
    return slots


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def book_appointment(payload: AppointmentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Book a slot. Only patients book for themselves; the slot row is locked FOR UPDATE."""
    if user.role != UserRole.PATIENT:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only patients can self-book")

    try:
        # Layer 1: lock the slot row — concurrent bookers block here
        slot = db.execute(
            select(TimeSlot).where(TimeSlot.id == payload.time_slot_id).with_for_update()
        ).scalar_one_or_none()
    except Exception:
        # SQLite (tests) has no real row-lock contention semantics identical to PG,
        # but the unique constraints below still backstop correctness.
        slot = db.get(TimeSlot, payload.time_slot_id)

    if slot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time slot not found")
    if slot.status != "available":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slot is no longer available")
    if _slot_has_passed(slot):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot book a slot in the past")

    doctor = db.get(Doctor, slot.doctor_id)
    if doctor is None or doctor.approval_status != "approved" or not doctor.is_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor is not currently bookable")

    patient = _get_or_create_patient(db, user)

    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=slot.doctor_id,
        hospital_id=slot.hospital_id,
        time_slot_id=slot.id,
        booked_by="patient",
        reason_note=payload.reason_note,
        reference_code=_reference_code(),
    )
    db.add(appointment)
    slot.status = "booked"
    try:
        db.commit()
    except Exception:
        # Layer 2 backstop fired (unique constraint) — someone else booked first
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Slot was just booked by someone else")

    db.refresh(appointment)
    record_audit(db, ACTION_APPOINTMENT_BOOK, actor_user_id=user.id, entity_type="appointment",
                 entity_id=appointment.id, hospital_id=slot.hospital_id,
                 detail={"reference_code": appointment.reference_code, "booked_by": "patient"})
    db.commit()
    return _to_read(db, appointment)


@router.post("/{appointment_id}/cancel", response_model=AppointmentRead)
def cancel_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentCancel,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appointment = db.get(Appointment, appointment_id)
    if appointment is None or appointment.status != "booked":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booked appointment not found")

    # patient may cancel own; staff may cancel within their hospital
    if user.role == UserRole.PATIENT:
        patient = db.scalar(select(Patient).where(Patient.user_id == user.id))
        if patient is None or patient.id != appointment.patient_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your appointment")
    elif user.role == UserRole.HOSPITAL_STAFF:
        from app.models.hospital import HospitalStaff

        staff_row = db.scalar(select(HospitalStaff).where(HospitalStaff.user_id == user.id))
        if staff_row is None or staff_row.hospital_id != appointment.hospital_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found")

    slot = db.get(TimeSlot, appointment.time_slot_id)
    appointment.status = "cancelled"
    appointment.cancelled_at = datetime.now(timezone.utc)
    appointment.cancellation_reason = payload.reason
    if slot is not None:
        slot.status = "available"
    db.commit()
    db.refresh(appointment)
    record_audit(db, ACTION_APPOINTMENT_CANCEL, actor_user_id=user.id, entity_type="appointment",
                 entity_id=appointment.id, hospital_id=appointment.hospital_id,
                 detail={"cancelled_by": user.role.value if hasattr(user.role, "value") else str(user.role)})
    db.commit()
    return _to_read(db, appointment)


@router.get("", response_model=list[AppointmentRead])
def my_appointments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Patients see their own bookings; staff see their hospital's bookings."""
    if user.role == UserRole.PATIENT:
        patient = _get_or_create_patient(db, user)
        stmt = select(Appointment).where(Appointment.patient_id == patient.id)
    elif user.role == UserRole.HOSPITAL_STAFF:
        from app.models.hospital import HospitalStaff

        staff_row = db.scalar(select(HospitalStaff).where(HospitalStaff.user_id == user.id))
        if staff_row is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not linked to a hospital")
        stmt = select(Appointment).where(Appointment.hospital_id == staff_row.hospital_id)
    elif user.role == UserRole.DOCTOR:
        doctor = db.scalar(select(Doctor).where(Doctor.user_id == user.id))
        if doctor is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No doctor profile")
        stmt = select(Appointment).where(Appointment.doctor_id == doctor.id)
    else:
        stmt = select(Appointment)

    return [_to_read(db, a) for a in db.scalars(stmt.order_by(Appointment.booked_at.desc()))]
