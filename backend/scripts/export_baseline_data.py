"""Export baseline data from PostgreSQL into MediConnect-AI/data/ CSV snapshots.

Exports reference, KB, anonymized symptom-log, and synthetic schedule/slot data
in UTF-8 CSV format without exporting user credentials or patient PII.

Usage (from backend/):
    .venv/Scripts/python scripts/export_baseline_data.py
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.doctor import Doctor, DoctorSpecialty, Specialty
from app.models.hospital import Hospital
from app.models.knowledge_base import KBDocument
from app.models.scheduling import Schedule, SymptomsAnalysisLog, TimeSlot

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    db = SessionLocal()
    try:
        # 1. Hospitals
        hospitals = list(db.scalars(select(Hospital).order_by(Hospital.name)))
        hospital_names = {h.id: h.name for h in hospitals}
        n_hosp = write_csv(
            DATA_ROOT / "01_raw_data" / "hospitals" / "hospitals_baseline.csv",
            [
                "id", "name", "city", "area", "address",
                "contact_phone", "contact_email", "approval_status", "created_at",
            ],
            [
                {
                    "id": str(h.id),
                    "name": h.name,
                    "city": h.city,
                    "area": h.area or "",
                    "address": h.address or "",
                    "contact_phone": h.contact_phone or "",
                    "contact_email": h.contact_email or "",
                    "approval_status": h.approval_status,
                    "created_at": h.created_at.isoformat() if h.created_at else "",
                }
                for h in hospitals
            ],
        )

        # 2. Specialties
        specialties = list(db.scalars(select(Specialty).order_by(Specialty.name)))
        spec_names = {s.id: s.name for s in specialties}
        n_spec = write_csv(
            DATA_ROOT / "01_raw_data" / "specialties" / "specialties_baseline.csv",
            ["id", "name", "description", "is_active"],
            [
                {
                    "id": str(s.id),
                    "name": s.name,
                    "description": s.description or "",
                    "is_active": s.is_active,
                }
                for s in specialties
            ],
        )

        # 3. Doctors (with hospital & primary specialty)
        doctors = list(db.scalars(select(Doctor).order_by(Doctor.full_name)))
        doctor_names = {d.id: d.full_name for d in doctors}
        doc_specs = list(db.scalars(select(DoctorSpecialty)))
        primary_spec_by_doc: dict = {}
        for ds in doc_specs:
            if ds.doctor_id not in primary_spec_by_doc or ds.is_primary:
                primary_spec_by_doc[ds.doctor_id] = spec_names.get(ds.specialty_id, "")

        n_doc = write_csv(
            DATA_ROOT / "01_raw_data" / "doctors" / "doctors_baseline.csv",
            [
                "id", "full_name", "hospital_id", "hospital_name", "primary_specialty",
                "qualification_text", "years_experience", "consultation_fee",
                "room_number", "bio", "is_verified", "approval_status", "created_at",
            ],
            [
                {
                    "id": str(d.id),
                    "full_name": d.full_name,
                    "hospital_id": str(d.hospital_id),
                    "hospital_name": hospital_names.get(d.hospital_id, ""),
                    "primary_specialty": primary_spec_by_doc.get(d.id, ""),
                    "qualification_text": d.qualification_text or "",
                    "years_experience": "" if d.years_experience is None else d.years_experience,
                    "consultation_fee": "" if d.consultation_fee is None else str(d.consultation_fee),
                    "room_number": d.room_number or "",
                    "bio": d.bio or "",
                    "is_verified": d.is_verified,
                    "approval_status": d.approval_status,
                    "created_at": d.created_at.isoformat() if d.created_at else "",
                }
                for d in doctors
            ],
        )

        # 4. Anonymized symptom analysis logs (no user_id / PII)
        symptom_logs = list(
            db.scalars(select(SymptomsAnalysisLog).order_by(SymptomsAnalysisLog.created_at))
        )
        n_sym = write_csv(
            DATA_ROOT / "01_raw_data" / "symptoms" / "symptoms_analysis_logs_baseline.csv",
            [
                "id", "raw_input", "suggested_specialty", "is_emergency_flag",
                "mode", "validation_status", "created_at",
            ],
            [
                {
                    "id": str(log.id),
                    "raw_input": log.raw_input,
                    "suggested_specialty": log.suggested_specialty or "",
                    "is_emergency_flag": log.is_emergency_flag,
                    "mode": log.mode,
                    "validation_status": log.validation_status,
                    "created_at": log.created_at.isoformat() if log.created_at else "",
                }
                for log in symptom_logs
            ],
        )

        # 5. KB documents baseline
        kb_docs = list(db.scalars(select(KBDocument).order_by(KBDocument.title)))
        n_kb = write_csv(
            DATA_ROOT / "08_medical_documents" / "kb_documents_baseline.csv",
            ["id", "title", "source_label", "status", "hospital_id", "content", "created_at"],
            [
                {
                    "id": str(doc.id),
                    "title": doc.title,
                    "source_label": doc.source_label,
                    "status": doc.status,
                    "hospital_id": str(doc.hospital_id) if doc.hospital_id else "",
                    "content": doc.content,
                    "created_at": doc.created_at.isoformat() if doc.created_at else "",
                }
                for doc in kb_docs
            ],
        )

        # 6. Synthetic schedules & time slots (labelled synthetic)
        schedules = list(db.scalars(select(Schedule).order_by(Schedule.doctor_id, Schedule.weekday)))
        n_sched = write_csv(
            DATA_ROOT / "11_appointment_data" / "synthetic" / "schedules_baseline.csv",
            [
                "id", "doctor_id", "doctor_name", "hospital_id", "hospital_name",
                "weekday", "start_time", "end_time", "slot_duration_minutes",
                "is_active", "is_synthetic",
            ],
            [
                {
                    "id": str(s.id),
                    "doctor_id": str(s.doctor_id),
                    "doctor_name": doctor_names.get(s.doctor_id, ""),
                    "hospital_id": str(s.hospital_id),
                    "hospital_name": hospital_names.get(s.hospital_id, ""),
                    "weekday": s.weekday,
                    "start_time": s.start_time.strftime("%H:%M"),
                    "end_time": s.end_time.strftime("%H:%M"),
                    "slot_duration_minutes": s.slot_duration_minutes,
                    "is_active": s.is_active,
                    "is_synthetic": True,
                }
                for s in schedules
            ],
        )

        slots = list(db.scalars(select(TimeSlot).order_by(TimeSlot.slot_date, TimeSlot.start_time)))
        n_slot = write_csv(
            DATA_ROOT / "11_appointment_data" / "synthetic" / "time_slots_baseline.csv",
            [
                "id", "schedule_id", "doctor_id", "doctor_name", "hospital_id",
                "hospital_name", "slot_date", "start_time", "end_time",
                "status", "is_synthetic",
            ],
            [
                {
                    "id": str(ts.id),
                    "schedule_id": str(ts.schedule_id) if ts.schedule_id else "",
                    "doctor_id": str(ts.doctor_id),
                    "doctor_name": doctor_names.get(ts.doctor_id, ""),
                    "hospital_id": str(ts.hospital_id),
                    "hospital_name": hospital_names.get(ts.hospital_id, ""),
                    "slot_date": ts.slot_date.isoformat(),
                    "start_time": ts.start_time.strftime("%H:%M"),
                    "end_time": ts.end_time.strftime("%H:%M"),
                    "status": ts.status,
                    "is_synthetic": True,
                }
                for ts in slots
            ],
        )

        print("BASELINE EXPORT COMPLETE")
        print(f"  Hospitals   : {n_hosp}")
        print(f"  Specialties : {n_spec}")
        print(f"  Doctors     : {n_doc}")
        print(f"  Symptom logs: {n_sym}")
        print(f"  KB docs     : {n_kb}")
        print(f"  Schedules   : {n_sched}")
        print(f"  Time slots  : {n_slot}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

