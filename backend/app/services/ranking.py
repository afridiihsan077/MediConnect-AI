"""Transparent, explainable doctor ranking engine (docs/05 §3).

Design rules implemented here:
- Deterministic, pure scoring — same inputs always produce the same order.
- Missing data is never a negative: a criterion without data is excluded and
  the remaining weights are re-normalized for that doctor (§3.3).
- Every result carries a per-criterion explanation plus a one-sentence summary
  (§3.2). An unexplained ranking must not exist.
"""
from dataclasses import dataclass, field

# Illustrative starting weights (docs/05 §3.1); tunable via config at wire-up.
DEFAULT_WEIGHTS: dict[str, float] = {
    "experience": 0.20,
    "availability": 0.30,
    "location": 0.15,
    "fee": 0.15,
    "feedback": 0.20,
}


@dataclass
class DoctorCandidate:
    doctor_id: str
    full_name: str
    years_experience: int | None
    open_slots_next_7d: int
    hospital_city: str
    hospital_area: str | None
    consultation_fee: float | None
    avg_rating: float | None          # 1..5, from completed appointments only
    rating_count: int


@dataclass
class CriterionScore:
    criterion: str
    value: str                        # human-readable raw value, e.g. "4.6/5 (12 ratings)"
    contribution: float | None        # weighted points; None = not considered
    note: str                         # e.g. "fee not yet published — not considered"


@dataclass
class RankedDoctor:
    candidate: DoctorCandidate
    score: float
    rank: int = 0
    criteria: list[CriterionScore] = field(default_factory=list)
    summary: str = ""


def _score_experience(c: DoctorCandidate, all_c: list[DoctorCandidate]) -> float | None:
    if c.years_experience is None:
        return None
    max_exp = max((d.years_experience or 0) for d in all_c) or 1
    return min(c.years_experience / max_exp, 1.0)


def _score_availability(c: DoctorCandidate, all_c: list[DoctorCandidate]) -> float | None:
    if c.open_slots_next_7d <= 0:
        return 0.0
    max_slots = max(d.open_slots_next_7d for d in all_c) or 1
    return min(c.open_slots_next_7d / max_slots, 1.0)


def _score_location(c: DoctorCandidate, wanted_city: str, wanted_area: str | None) -> float | None:
    if not wanted_city:
        return None
    if c.hospital_city.strip().lower() != wanted_city.strip().lower():
        return 0.0
    if wanted_area and c.hospital_area and c.hospital_area.strip().lower() == wanted_area.strip().lower():
        return 1.0
    return 0.6 if not wanted_area else 0.4


def _score_fee(c: DoctorCandidate, all_c: list[DoctorCandidate]) -> float | None:
    fees = [d.consultation_fee for d in all_c if d.consultation_fee is not None]
    if c.consultation_fee is None or not fees:
        return None
    max_fee, min_fee = max(fees), min(fees)
    if max_fee == min_fee:
        return 1.0
    # lower relative fee scores better
    return (max_fee - c.consultation_fee) / (max_fee - min_fee)


def _score_feedback(c: DoctorCandidate) -> float | None:
    if c.avg_rating is None or c.rating_count == 0:
        return None
    # slight dampening for very few ratings keeps the score honest
    damp = min(c.rating_count / 10.0, 1.0)
    return (c.avg_rating / 5.0) * (0.7 + 0.3 * damp)


HUMAN_LABEL = {
    "experience": "Experience",
    "availability": "Availability",
    "location": "Location",
    "fee": "Fee",
    "feedback": "Patient feedback",
}


def _raw_value(criterion: str, c: DoctorCandidate, city: str, area: str | None) -> str:
    if criterion == "experience":
        return f"{c.years_experience} years" if c.years_experience is not None else "not recorded"
    if criterion == "availability":
        return f"{c.open_slots_next_7d} open slots (next 7 days)"
    if criterion == "location":
        return f"{c.hospital_city}/{c.hospital_area or '—'} (wanted {city}/{area or 'any'})"
    if criterion == "fee":
        return f"PKR {c.consultation_fee:.0f}" if c.consultation_fee is not None else "not published"
    return f"{c.avg_rating:.1f}/5 ({c.rating_count} ratings)" if c.avg_rating is not None else "no verified ratings yet"


_NOT_CONSIDERED = {
    "experience": "experience not recorded — not considered in this ranking",
    "fee": "fee not yet published — not considered in this ranking",
    "feedback": "no verified ratings yet — not considered in this ranking",
    "location": "no preferred city given — not considered in this ranking",
    "availability": "",  # availability is always known (0 = genuinely unavailable)
}


def rank_doctors(
    candidates: list[DoctorCandidate],
    wanted_city: str = "",
    wanted_area: str | None = None,
    weights: dict[str, float] | None = None,
) -> list[RankedDoctor]:
    """Score candidates; missing data excludes a criterion and re-normalizes weights."""
    w = dict(DEFAULT_WEIGHTS if weights is None else weights)
    results: list[RankedDoctor] = []

    for c in candidates:
        raw = {
            "experience": _score_experience(c, candidates),
            "availability": _score_availability(c, candidates),
            "location": _score_location(c, wanted_city, wanted_area),
            "fee": _score_fee(c, candidates),
            "feedback": _score_feedback(c),
        }

        active = {k: (s, w[k]) for k, s in raw.items() if s is not None and w.get(k, 0) > 0}
        weight_sum = sum(wt for _, wt in active.values()) or 1.0

        criteria: list[CriterionScore] = []
        total = 0.0
        for k, s in raw.items():
            if k in active:
                score_v, wt = active[k]
                contribution = wt / weight_sum * score_v
                total += contribution
                criteria.append(CriterionScore(k, _raw_value(k, c, wanted_city, wanted_area), round(contribution, 4), ""))
            else:
                note = _NOT_CONSIDERED.get(k, "not considered in this ranking")
                criteria.append(CriterionScore(k, _raw_value(k, c, wanted_city, wanted_area), None, note))

        results.append(RankedDoctor(candidate=c, score=round(total, 4), criteria=criteria))

    # deterministic order: score desc, then name asc as tie-break
    results.sort(key=lambda r: (-r.score, r.candidate.full_name))
    for i, r in enumerate(results, start=1):
        r.rank = i
        r.summary = _summarize(r)
    return results


def _summarize(r: RankedDoctor) -> str:
    contributing = [c for c in r.criteria if c.contribution is not None and c.contribution > 0]
    contributing.sort(key=lambda c: -c.contribution)
    top = [HUMAN_LABEL[c.criterion].lower() for c in contributing[:2]]
    skipped = [c.note for c in r.criteria if c.contribution is None and c.note]
    parts = [f"Ranked #{r.rank}"]
    if top:
        parts.append(f"mainly because of {' and '.join(top)}")
    else:
        parts.append("as a baseline match (no strong distinguishing data)")
    if skipped:
        parts.append("; " + "; ".join(skipped))
    return " ".join(p for p in parts if p) + "."
