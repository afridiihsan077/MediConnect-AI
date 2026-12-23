"""Pydantic schemas for schedules, time slots, and appointments (Phase 3)."""
import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------- Schedule ----------
class ScheduleCreate(BaseModel):
    doctor_id: uuid.UUID
    weekday: int = Field(ge=0, le=6, description="0=Monday … 6=Sunday")
    start_time: time
    end_time: time
    slot_duration_minutes: int = Field(default=30, ge=10, le=120)

    @model_validator(mode="after")
    def _times_valid(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class ScheduleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doctor_id: uuid.UUID
    hospital_id: uuid.UUID
    weekday: int
    start_time: time
    end_time: time
    slot_duration_minutes: int
    is_active: bool


# ---------- Time slots ----------
class SlotGenerateRequest(BaseModel):
    """Generate concrete slots from a doctor's schedules for a date range."""
    doctor_id: uuid.UUID
    from_date: date
    to_date: date = Field(description="inclusive; max 31 days ahead of from_date")

    @model_validator(mode="after")
    def _range_valid(self):
        if self.to_date < self.from_date:
            raise ValueError("to_date must be >= from_date")
        if (self.to_date - self.from_date).days > 31:
            raise ValueError("range must be at most 31 days")
        return self


class SlotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    doctor_id: uuid.UUID
    hospital_id: uuid.UUID
    slot_date: date
    start_time: time
    end_time: time
    status: str


# ---------- Appointment ----------
class AppointmentCreate(BaseModel):
    time_slot_id: uuid.UUID
    reason_note: str | None = Field(default=None, max_length=1000)


class AppointmentCancel(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    doctor_id: uuid.UUID
    hospital_id: uuid.UUID
    time_slot_id: uuid.UUID
    status: str
    booked_by: str
    reason_note: str | None
    reference_code: str
    booked_at: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None
    # Joined display fields, populated by the appointments routes so a
    # patient can see who/where/when without extra public-list lookups
    # (which fail if the doctor later leaves the verified public list).
    doctor_name: str | None = None
    hospital_name: str | None = None
    slot_date: date | None = None
    slot_start_time: time | None = None
    slot_end_time: time | None = None
