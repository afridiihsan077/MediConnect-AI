"""Append-only audit log for security-relevant events (docs/04 §3.14, docs/09).

Records actor, action, entity, and hospital scope for: auth events,
approval decisions, booking/cancellation, and KB changes. No UPDATE/DELETE
endpoints exist — the log is append-only by design.
"""
import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base_class import Base
from app.models.user import utcnow

# Canonical action names (dot-namespace)
ACTION_LOGIN = "auth.login"
ACTION_LOGIN_FAILED = "auth.login_failed"
ACTION_REGISTER = "auth.register"
ACTION_HOSPITAL_APPROVE = "hospital.approve"
ACTION_HOSPITAL_REJECT = "hospital.reject"
ACTION_DOCTOR_APPROVE = "doctor.approve"
ACTION_DOCTOR_REJECT = "doctor.reject"
ACTION_APPOINTMENT_BOOK = "appointment.book"
ACTION_APPOINTMENT_CANCEL = "appointment.cancel"
ACTION_KB_INGEST = "kb.ingest"
ACTION_KB_STATUS = "kb.status"
ACTION_SYMPTOM_ANALYSIS = "symptoms.analyze"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    # Integer (not BigInteger) so SQLite autoincrement works; PG gets int4 identity
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    hospital_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("hospitals.id"), nullable=True, index=True)
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def record_audit(
    db,
    action: str,
    actor_user_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    hospital_id: uuid.UUID | None = None,
    detail: dict | None = None,
) -> AuditLog:
    """Append one audit row. Caller commits (same transaction as the action)."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        hospital_id=hospital_id,
        detail=detail,
    )
    db.add(entry)
    return entry
