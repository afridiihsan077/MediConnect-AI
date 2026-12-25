"""Symptom-to-specialty analysis with safety-first design (docs/05 §2).

Two layers of emergency detection, both always active (identical safety in
Mock and Live modes):
  Layer 1 — deterministic red-flag phrase scan, runs BEFORE any model call.
  Layer 2 — the analysis provider (LLM or mock) also flags emergencies.

The provider interface is mode-agnostic: `analyze()` returns the same Pydantic
schema whether it is the mock keyword engine or a live LLM. The backend then
validates the specialty against the database before anything reaches a patient.
"""
from abc import ABC, abstractmethod

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Contract (identical for mock and live providers — docs/05 §8.2)
# ---------------------------------------------------------------------------


class SymptomAnalysisResult(BaseModel):
    primary_specialty: str | None
    alternate_specialty: str | None = None
    confidence: str = Field(pattern="^(high|medium|low|mock)$")
    emergency_flag: bool = False
    emergency_reason: str | None = None
    red_flag_symptoms: list[str] = Field(default_factory=list)
    rationale: str
    followup_questions: list[str] = Field(default_factory=list)
    mode: str = Field(pattern="^(live|mock)$")


# ---------------------------------------------------------------------------
# Layer 1: deterministic emergency detection (recall over precision)
# ---------------------------------------------------------------------------

RED_FLAG_PHRASES: list[tuple[str, str]] = [
    ("chest pain", "chest pain"),
    ("severe chest", "severe chest pain"),
    ("crushing chest", "crushing chest pain"),
    ("chest pressure", "possible cardiac event"),
    ("chest discomfort", "possible cardiac event"),
    ("pressure in chest", "possible cardiac event"),
    ("arm pain", "possible cardiac event"),
    ("left arm pain", "possible cardiac event"),
    ("pain spreading to arm", "possible cardiac event"),
    ("pain radiating to arm", "possible cardiac event"),
    ("spreads to arm", "possible cardiac event"),
    ("can't breathe", "severe breathing difficulty"),
    ("cannot breathe", "severe breathing difficulty"),
    ("difficulty breathing", "breathing difficulty"),
    ("shortness of breath", "breathing difficulty"),
    ("breathless", "breathlessness"),
    ("uncontrolled bleeding", "uncontrolled bleeding"),
    ("heavy bleeding", "heavy bleeding"),
    ("bleeding heavily", "heavy bleeding"),
    ("blood loss", "blood loss"),
    ("unconscious", "unconsciousness"),
    ("passed out", "loss of consciousness"),
    ("fainted", "loss of consciousness"),
    ("seizure", "seizure/convulsion"),
    ("convulsion", "seizure/convulsion"),
    ("fits", "seizure/convulsion"),
    ("slurred speech", "possible stroke signs"),
    ("facial droop", "possible stroke signs"),
    ("face is drooping", "possible stroke signs"),
    ("one side is weak", "possible stroke signs"),
    ("one-sided weakness", "possible stroke signs"),
    ("weakness on one side", "possible stroke signs"),
    ("speech difficulty", "possible stroke signs"),
    ("difficulty speaking", "possible stroke signs"),
    ("trouble speaking", "possible stroke signs"),
    ("suicidal", "suicidal intent"),
    ("kill myself", "suicidal intent"),
    ("end my life", "suicidal intent"),
    ("overdose", "possible overdose"),
    ("poisoning", "possible poisoning"),
    ("severe burn", "severe burn"),
    ("broken bone", "major trauma"),
    ("fracture", "major trauma"),
    ("accident", "major trauma"),
    ("high fever baby", "infant with high fever"),
    ("stiff neck with fever", "possible meningitis signs"),
]


def detect_emergency(text: str) -> tuple[bool, list[str]]:
    """Layer 1 scan. Returns (flag, matched reasons). False alarms are acceptable."""
    lowered = text.lower()
    hits: list[str] = []
    for phrase, reason in RED_FLAG_PHRASES:
        if phrase in lowered and reason not in hits:
            hits.append(reason)
    return (len(hits) > 0, hits)


# ---------------------------------------------------------------------------
# Mock provider: deterministic keyword → specialty mapping (docs/05 §2.4)
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Controlled specialty catalogue (canonical names)
# ---------------------------------------------------------------------------

ROUTING_SPECIALTIES: frozenset[str] = frozenset({
    "Cardiology",
    "Dentistry",
    "Dermatology",
    "ENT",
    "Endocrinology",
    "Gastroenterology",
    "General Medicine",
    "General Surgery",
    "Gynecology",
    "Nephrology",
    "Neurology",
    "Ophthalmology",
    "Orthopedics",
    "Pediatrics",
    "Plastic Surgery",
    "Psychiatry",
    "Pulmonology",
    "Urology",
})

DIRECTORY_ONLY_SPECIALTIES: frozenset[str] = frozenset({
    "Anesthesia",
    "Breast Surgery",
    "Cardiothoracic Surgery",
    "Emergency Medicine",
    "Nuclear Medicine",
    "Palliative Care",
    "Physical Therapy & Rehabilitation",
    "Radiology",
    "Surgical Oncology",
    "Transplant Surgery",
})

SPECIALTY_ALIASES: dict[str, str] = {
    "Cardiology (Pediatric Cardiology)": "Cardiology",
    "Endocrinology / Diabetes": "Endocrinology",
    "Gastroenterology & Hepatology": "Gastroenterology",
    "General & Laparoscopic Surgery": "General Surgery",
    "Ophthalmology (Vitreo-retina)": "Ophthalmology",
    "Orthopedic Surgery": "Orthopedics",
    "Pediatric Neurology": "Pediatrics",
    "Pediatric Urology": "Pediatrics",
}

KEYWORD_SPECIALTY_MAP: list[tuple[tuple[str, ...], str]] = [
    (("rash", "itching", "skin", "acne", "eczema", "hair loss"), "Dermatology"),
    (("chest", "heart", "palpitation", "blood pressure", "hypertension"), "Cardiology"),
    (("fever", "cough", "flu", "cold", "sore throat", "body ache", "body pain", "tiredness", "weakness", "headache"), "General Medicine"),
    (("stomach", "abdominal", "digest", "acidity", "vomit", "diarrhea", "constipation"), "Gastroenterology"),
    (("bone", "joint", "knee", "back pain", "shoulder pain", "sprain"), "Orthopedics"),
    (("ear", "nose", "throat", "sinus", "tonsil", "hearing"), "ENT"),
    (("ear pain", "ear", "nose", "throat", "sinus", "tonsil", "hearing"), "ENT"),
    (("anxiety", "anxious", "depress", "stress", "panic", "sleep problem", "insomnia", "feeling sad", "low mood", "uninterested", "emotionally exhausted"), "Psychiatry"),
    (("child", "baby", "infant", "toddler", "kid "), "Pediatrics"),
    (("pregnan", "menstrual", "menstrual period", "gynec", "menstruation", "irregular period"), "Gynecology"),
    (("tooth", "teeth", "gum", "dental"), "Dentistry"),
    (("eye", "vision", "blurry", "sight"), "Ophthalmology"),
    (("migraine", "dizzy", "dizziness", "numbness", "tremor", "seizure"), "Neurology"),
    (("urine", "kidney", "burning urination", "urination"), "Urology"),
    (("urine", "burning urination", "urination", "prostate"), "Urology"),
    (("kidney", "renal", "dialysis", "creatinine"), "Nephrology"),
    (("asthma", "wheez", "breathing problem"), "Pulmonology"),
    (("diabetes", "blood sugar", "thyroid", "insulin", "hormone"), "Endocrinology"),
    (("hernia", "appendix", "appendicitis", "gallbladder", "surgery"), "General Surgery"),
    (("burn scar", "reconstructive", "cleft", "plastic surgery"), "Plastic Surgery"),
]


class SymptomAnalysisProvider(ABC):
    """Mode-agnostic provider contract (live LLM implements the same schema)."""

    @abstractmethod
    def analyze(self, text: str, emergency_hits: list[str]) -> SymptomAnalysisResult: ...


class MockSymptomProvider(SymptomAnalysisProvider):
    def analyze(self, text: str, emergency_hits: list[str]) -> SymptomAnalysisResult:
        lowered = text.lower()
        matches: list[tuple[int, str]] = []
        for keywords, specialty in KEYWORD_SPECIALTY_MAP:
            hits = sum(1 for k in keywords if k in lowered)
            if hits > 0:
                matches.append((hits, specialty))
        best: dict[str, int] = {}
        for hits, specialty in matches:
            best[specialty] = max(best.get(specialty, 0), hits)
        matches = [(hits, specialty) for specialty, hits in best.items()]
        matches.sort(key=lambda m: (-m[0], m[1]))

        if emergency_hits:
            primary = matches[0][1] if matches else "General Medicine"
            return SymptomAnalysisResult(
                primary_specialty=primary,
                confidence="mock",
                emergency_flag=True,
                emergency_reason="; ".join(emergency_hits),
                red_flag_symptoms=emergency_hits,
                rationale=(
                    "Your description includes warning signs that may need urgent, in-person care. "
                    "This simplified analysis strongly advises seeking immediate medical attention; "
                    "booking a routine appointment is not the right first step for these symptoms."
                ),
                followup_questions=[],
                mode="mock",
            )

        if not matches:
            return SymptomAnalysisResult(
                primary_specialty=None,
                confidence="low",
                rationale=(
                    "The simplified (mock) analysis could not map your description to a specialty. "
                    "Please browse the full specialty list and choose the closest match, or add more detail."
                ),
                mode="mock",
            )

        primary = matches[0][1]
        alternate = matches[1][1] if len(matches) > 1 else None
        # A child patient goes to Pediatrics first, whatever the symptom
        # keywords score: fever+cough in a five-year-old is a pediatric
        # presentation, not General Medicine or Pulmonology.
        if any(k in lowered for k in ("child", "baby", "infant", "toddler", "kid ", "year-old", "year old", "months old")):
            if primary != "Pediatrics":
                alternate = primary
            primary = "Pediatrics"
        confidence = "high" if matches[0][0] >= 2 else "medium"
        return SymptomAnalysisResult(
            primary_specialty=primary,
            alternate_specialty=alternate,
            confidence=confidence,
            rationale=f"Simplified keyword analysis matched your description to {primary}"
            + (f" (alternate: {alternate})" if alternate else "")
            + ". This is guidance for choosing a specialty, not a diagnosis.",
            followup_questions=[
                "How long have you had these symptoms?",
                "Are the symptoms constant or do they come and go?",
            ],
            mode="mock",
        )


class LiveSymptomProvider(SymptomAnalysisProvider):
    """Live LLM provider — wired in the AI integration phase (LangChain)."""

    def analyze(self, text: str, emergency_hits: list[str]) -> SymptomAnalysisResult:
        raise NotImplementedError("Live LLM provider is configured but not yet wired (Phase 5/6)")
