"""Schedule management and slot generation (Phase 3).

Staff manage weekly schedules for doctors in their own hospital; slot
generation materializes them into bookable time_slots rows.
"""
import uuid
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models.doctor import Doctor
from app.models.hospital import HospitalStaff
from app.models.scheduling import Schedule, TimeSlot
from app.models.user import User
from app.schemas.scheduling import ScheduleCreate, ScheduleRead, SlotGenerateRequest, SlotRead

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _staff_hospital_id(db: Session, user: User) -> uuid.UUID:
    row = db.scalar(select(HospitalStaff).where(HospitalStaff.user_id == user.id))
    if row is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is not linked to a hospital")
    return row.hospital_id


def _own_doctor(db: Session, staff: User, doctor_id: uuid.UUID) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None or doctor.hospital_id != _staff_hospital_id(db, staff):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found")
    return doctor


@router.post("", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
def create_schedule(payload: ScheduleCreate, staff: User = Depends(require_roles("hospital_staff")), db: Session = Depends(get_db)):
    doctor = _own_doctor(db, staff, payload.doctor_id)
    clash = db.scalar(
        select(Schedule).where(
            Schedule.doctor_id == doctor.id,
            Schedule.weekday == payload.weekday,
            Schedule.start_time == payload.start_time,
        )
    )
    if clash is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Identical schedule already exists")
    schedule = Schedule(hospital_id=doctor.hospital_id, **payload.model_dump())
    db.add(schedule)
    db.commit()
    db.refresh(schedule)
    return schedule


@router.get("", response_model=list[ScheduleRead])
def list_schedules(
    doctor_id: uuid.UUID = Query(),
    staff: User = Depends(require_roles("hospital_staff")),
    db: Session = Depends(get_db),
):
    _own_doctor(db, staff, doctor_id)
    return list(db.scalars(select(Schedule).where(Schedule.doctor_id == doctor_id, Schedule.is_active.is_(True))))


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_schedule(schedule_id: uuid.UUID, staff: User = Depends(require_roles("hospital_staff")), db: Session = Depends(get_db)):
    schedule = db.get(Schedule, schedule_id)
    if schedule is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    _own_doctor(db, staff, schedule.doctor_id)
    schedule.is_active = False
    db.commit()


@router.post("/generate-slots", response_model=list[SlotRead])
def generate_slots(payload: SlotGenerateRequest, staff: User = Depends(require_roles("hospital_staff")), db: Session = Depends(get_db)):
    """Materialize schedules into concrete time_slots for a date range (idempotent)."""
    doctor = _own_doctor(db, staff, payload.doctor_id)
    schedules = list(
        db.scalars(select(Schedule).where(Schedule.doctor_id == doctor.id, Schedule.is_active.is_(True)))
    )
    if not schedules:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doctor has no active schedules")

    # existing slots in range (idempotency: skip already-generated)
    existing = {
        (s.slot_date, s.start_time)
        for s in db.scalars(
            select(TimeSlot).where(
                TimeSlot.doctor_id == doctor.id,
                TimeSlot.slot_date >= payload.from_date,
                TimeSlot.slot_date <= payload.to_date,
            )
        )
    }

    created: list[TimeSlot] = []
    today = datetime.utcnow().date()
    day = payload.from_date
    while day <= payload.to_date:
        weekday = day.weekday()
        for sched in schedules:
            if sched.weekday != weekday:
                continue
            cursor = datetime.combine(day, sched.start_time)
            end = datetime.combine(day, sched.end_time)
            while cursor + timedelta(minutes=sched.slot_duration_minutes) <= end:
                slot_start = cursor.time()
                if (day, slot_start) not in existing and day >= today:
                    created.append(
                        TimeSlot(
                            schedule_id=sched.id,
                            doctor_id=doctor.id,
                            hospital_id=doctor.hospital_id,
                            slot_date=day,
                            start_time=slot_start,
                            end_time=(cursor + timedelta(minutes=sched.slot_duration_minutes)).time(),
                        )
                    )
                cursor += timedelta(minutes=sched.slot_duration_minutes)
        day += timedelta(days=1)

    db.add_all(created)
    db.commit()
    stmt = (
        select(TimeSlot)
        .where(
            TimeSlot.doctor_id == doctor.id,
            TimeSlot.slot_date >= payload.from_date,
            TimeSlot.slot_date <= payload.to_date,
        )
        .order_by(TimeSlot.slot_date, TimeSlot.start_time)
    )
    return list(db.scalars(stmt))
