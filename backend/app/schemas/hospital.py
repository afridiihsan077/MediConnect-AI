"""Pydantic schemas for hospitals, specialties, and doctors (Phase 2)."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


# ---------- Hospital ----------
class HospitalCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=80, default="Peshawar")
    area: str | None = Field(default=None, max_length=120)
    address: str | None = Field(default=None, max_length=500)
    contact_phone: str | None = Field(default=None, max_length=20)
    contact_email: str | None = Field(default=None, max_length=255)


class HospitalStatusUpdate(BaseModel):
    approval_status: str = Field(pattern="^(approved|rejected|pending)$")


class HospitalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    city: str
    area: str | None
    address: str | None
    contact_phone: str | None
    contact_email: str | None
    approval_status: str
    created_at: datetime


# ---------- Specialty ----------
class SpecialtyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None


class SpecialtyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool


# ---------- Doctor ----------
class DoctorCreate(BaseModel):
    """Staff creates a doctor account (user) + profile inside their own hospital."""
    email: str = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=150)
    qualification_text: str | None = None
    years_experience: int | None = Field(default=None, ge=0)
    consultation_fee: float | None = Field(default=None, ge=0)
    room_number: str | None = Field(default=None, max_length=30)
    bio: str | None = None
    specialty_ids: list[uuid.UUID] = Field(default_factory=list)
    primary_specialty_id: uuid.UUID | None = None


class DoctorUpdate(BaseModel):
    qualification_text: str | None = None
    years_experience: int | None = Field(default=None, ge=0)
    consultation_fee: float | None = Field(default=None, ge=0)
    room_number: str | None = Field(default=None, max_length=30)
    bio: str | None = None


class DoctorStatusUpdate(BaseModel):
    approval_status: str = Field(pattern="^(approved|rejected|pending)$")


class SpecialtyEmbed(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_primary: bool

    @model_validator(mode="before")
    @classmethod
    def _flatten_specialty(cls, data):
        """Accept a DoctorSpecialty row by pulling name from its specialty relation."""
        specialty = getattr(data, "specialty", None)
        if specialty is not None:
            return {"id": data.id, "name": specialty.name, "is_primary": data.is_primary}
        return data


class DoctorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    hospital_id: uuid.UUID
    full_name: str
    qualification_text: str | None
    years_experience: int | None
    consultation_fee: float | None
    room_number: str | None
    bio: str | None
    is_verified: bool
    approval_status: str
    specialties: list[SpecialtyEmbed] = []
