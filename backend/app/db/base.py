"""Declarative base and model imports so Alembic/creates-all sees every table."""
from app.db.base_class import Base  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.hospital import Hospital, HospitalStaff  # noqa: F401
from app.models.doctor import Doctor, DoctorSpecialty, Specialty  # noqa: F401
from app.models.audit import AuditLog  # noqa: F401
from app.models.knowledge_base import KBChunk, KBDocument
from app.models.scheduling import Appointment, Patient, Schedule, SymptomsAnalysisLog, TimeSlot  # noqa: F401
