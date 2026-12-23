"""Symptom analysis + recommendation endpoints (Phase 5).

Safety flow:
  patient text → Layer-1 deterministic emergency scan → provider
  (Mock or Live) → Pydantic validated result → backend validates specialty
  → save audit log → return guidance + suggested specialty.
No diagnosis is ever produced; the response only guides the patient.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.doctor import Doctor, DoctorSpecialty, Specialty
from app.models.scheduling import SymptomsAnalysisLog, TimeSlot
from app.models.user import User
from app.services.symptoms import MockSymptomProvider, SymptomAnalysisResult, detect_emergency

router = APIRouter(prefix="/symptoms", tags=["symptoms"])


class AnalysisResponse(BaseModel):
    primary_specialty: str | None = None
    alternate_specialty: str | None = None
    confidence: str = Field(pattern="^(high|medium|low|mock)$", default="mock")
    emergency_flag: bool = False
    emergency_reason: str | None = None
    red_flag_symptoms: list[str] = Field(default_factory=list)
    rationale: str = ""
    followup_questions: list[str] = Field(default_factory=list)
    mode: str = "mock"
    guidance: str = ""
    suggested_doctors: list[dict] = Field(default_factory=list)


GUIDANCE = (
    "Please seek immediate medical care if these are emergency symptoms. "
    "This analysis is informational and not a medical diagnosis; consult a qualified doctor."
)


def _suggest_doctors(db: Session, specialty: str | None) -> list[dict]:
    """Candidate doctors with open slots for the suggested specialty (docs/05 §3)."""
    if not specialty:
        return []
    spec = db.scalar(select(Specialty).where(Specialty.name.ilike(specialty)))
    if spec is None:
        return []

    rows = db.execute(
        select(
            Doctor.id,
            Doctor.full_name,
            Doctor.consultation_fee,
            Doctor.hospital_id,
        )
        .join(DoctorSpecialty, DoctorSpecialty.doctor_id == Doctor.id)
        .where(
            DoctorSpecialty.specialty_id == spec.id,
            Doctor.approval_status == "approved",
            Doctor.is_verified.is_(True),
        )
    ).fetchall()

    results: list[dict] = []
    today = date.today()
    for r in rows:
        slots = db.scalars(
            select(TimeSlot).where(
                TimeSlot.doctor_id == r[0],
                TimeSlot.status == "available",
                TimeSlot.slot_date >= today,
                TimeSlot.slot_date <= today + timedelta(days=7),
            )
        ).all()
        open_count = len(slots)
        if open_count == 0:
            continue
        results.append(
            {
                "doctor_id": str(r[0]),
                "full_name": r[1],
                "specialty": spec.name,
                "open_slots_next_7d": open_count,
                "consultation_fee": float(r[2]) if r[2] is not None else None,
            }
        )
    return results


@router.post("/analyze", response_model=AnalysisResponse)
def analyze_symptoms(
    text: str = Query(min_length=3, max_length=2000, description="Patient symptom description (3-2000 chars)"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    """Accept free-text symptom description; return validated, safe guidance."""
    text = text.strip()
    emergency, hits = detect_emergency(text)
    provider = MockSymptomProvider()
    result: SymptomAnalysisResult = provider.analyze(text, emergency_hits=hits)

    if result.primary_specialty is not None:
        exists = db.scalar(select(Specialty).where(Specialty.name == result.primary_specialty))
        if exists is None and not emergency:
            # Provider matched a keyword to a specialty not in the catalogue,
            # so the patient-facing result must be consistent: null the primary
            # AND rewrite the rationale (the old rationale still named it).
            result.primary_specialty = None
            result.confidence = "low"
            result.rationale = (
                "The simplified (mock) analysis could not map your description to a "
                "specialty in the available catalogue. Please browse the full specialty "
                "list and choose the closest match, or add more detail."
            )

    log = SymptomsAnalysisLog(
        user_id=user.id,
        raw_input=text,
        structured_output=result.model_dump(),
        suggested_specialty=result.primary_specialty,
        is_emergency_flag=emergency or result.emergency_flag,
        mode=result.mode,
        validation_status="valid",
    )
    db.add(log)
    db.commit()

    if emergency:
        result = SymptomAnalysisResult(
            primary_specialty=result.primary_specialty,
            alternate_specialty=result.alternate_specialty,
            confidence=result.confidence,
            emergency_flag=True,
            emergency_reason="; ".join(hits),
            red_flag_symptoms=hits,
            rationale=(
                "Your description contains warning signs that may require urgent care. "
                "Please seek emergency medical attention now; booking a routine appointment is not appropriate."
            ),
            followup_questions=[],
            mode=result.mode,
        )

    return AnalysisResponse(
        primary_specialty=result.primary_specialty,
        alternate_specialty=result.alternate_specialty,
        confidence=result.confidence,
        emergency_flag=emergency or result.emergency_flag,
        emergency_reason="; ".join(hits) or result.emergency_reason,
        red_flag_symptoms=hits or result.red_flag_symptoms,
        rationale=result.rationale,
        followup_questions=result.followup_questions,
        mode=result.mode,
        guidance=GUIDANCE,
        # Emergency red flags stop routine booking: never suggest doctors.
        suggested_doctors=[] if (emergency or result.emergency_flag) else _suggest_doctors(db, result.primary_specialty),
    )
