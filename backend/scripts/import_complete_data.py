"""Import MediConnect AI complete data package into the dev SQLite DB.

Imports from /tmp/mediconnect_inspection/complete/mediconnect-ai/data/:
  - seed_directory_v2_phase2.csv   -> hospitals (7), specialties (17), doctors (24)
  - rag_knowledge_register_v1.csv  -> KB documents (14)  (register content only, honest labels)
  - synthetic/*                    -> schedules (24), slots (734), patients (50), appointments (80)

Idempotent for hospitals/specialties/doctors/users/KB docs (get-or-create by name/email).
Wipes and recreates: schedules, time_slots, patients, appointments, kb_chunks, kb_documents.

Run from backend/:  .venv/Scripts/python scripts/import_complete_data.py
"""
import csv
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.db.base import Base
from app.models.user import User, UserRole
from app.models.hospital import Hospital, HospitalStaff
from app.models.doctor import Doctor, DoctorSpecialty, Specialty
from app.models.scheduling import Schedule, TimeSlot, Appointment, Patient
from app.models.knowledge_base import KBDocument, KBChunk
from app.services.embedding import MockEmbeddingService

import os
DATA_DIR = Path(os.environ.get("MEDICONNECT_DATA_DIR", Path(__file__).resolve().parents[2] / "data"))

DEFAULT_PASSWORD = "Demo1234!"

DAY_MAP = {
    "Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3,
    "Friday": 4, "Saturday": 5, "Sunday": 6,
}


def slug_email(name: str) -> str:
    n = name.lower()
    for prefix in ("dr. ", "prof. dr. ", "prof. "):
        if n.startswith(prefix):
            n = n[len(prefix):]
    n = n.replace("(", "").replace(")", "").replace("/", " ")
    n = ".".join(n.split())
    return f"{n}@mediconnect.example.com"



def approval_for(row) -> str:
    """Fix A: never auto-approve unverified doctors on import."""
    if not parse_bool(row.get("is_verified", "")):
        return "pending"
    rec = (row.get("approval_status_recommended") or "").strip().lower()
    return rec if rec in ("approved", "pending") else "approved"

def parse_bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y")


def parse_date(v: str):
    return datetime.strptime(v.strip(), "%Y-%m-%d").date()


def parse_time(v: str):
    return datetime.strptime(v.strip(), "%H:%M").time()



def run_import(db, data_dir, include_synthetic=False, include_kb=False):
    """Import hospitals/specialties/doctors from the verified data package.

    Unverified doctors are always imported as pending (Fix A), whatever the
    recommended status says. Synthetic/KB sections are opt-in and currently
    handled by main() for the full package layout.
    """
    data_dir = Path(data_dir)
    hospitals = {}
    with open(data_dir / "hospitals.csv", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            name = row["hospital_name"].strip()
            hosp = db.scalar(select(Hospital).where(Hospital.name == name))
            if hosp is None:
                hosp = Hospital(name=name, city="Peshawar", approval_status="approved")
                db.add(hosp); db.flush()
            hospitals[name] = hosp
    specialties = {}
    spec_file = data_dir / "specialties_catalogue.csv"
    if spec_file.exists():
        with open(spec_file, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                name = row["specialty_canonical"].strip()
                spec = db.scalar(select(Specialty).where(Specialty.name == name))
                if spec is None:
                    spec = Specialty(name=name); db.add(spec); db.flush()
                specialties[name] = spec
    with open(data_dir / "doctors_all93.csv", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            name = row["doctor_name"].strip()
            hosp = hospitals[row["hospital_name"].strip()]
            spec_name = (row.get("specialty_canonical") or row.get("specialty_original") or "").strip()
            spec = specialties.get(spec_name)
            if spec is None and spec_name:
                spec = db.scalar(select(Specialty).where(Specialty.name == spec_name))
                if spec is None:
                    spec = Specialty(name=spec_name); db.add(spec); db.flush()
                specialties[spec_name] = spec
            doctor = db.scalar(select(Doctor).where(Doctor.full_name == name, Doctor.hospital_id == hosp.id))
            verified = parse_bool(row.get("is_verified", ""))
            if doctor is None:
                email = slug_email(name)
                user = db.scalar(select(User).where(User.email == email))
                if user is None:
                    user = User(email=email, hashed_password=hash_password(DEFAULT_PASSWORD),
                                full_name=name, role=UserRole.DOCTOR)
                    db.add(user); db.flush()
                doctor = Doctor(user_id=user.id, hospital_id=hosp.id, full_name=name)
                db.add(doctor); db.flush()
            doctor.qualification_text = (row.get("qualification") or "").strip() or None
            fee = (row.get("consultation_fee_pkr") or "").strip()
            doctor.consultation_fee = float(fee) if fee else None
            doctor.is_verified = verified
            doctor.approval_status = approval_for(row)
            if spec is not None:
                link = db.scalar(select(DoctorSpecialty).where(
                    DoctorSpecialty.doctor_id == doctor.id,
                    DoctorSpecialty.specialty_id == spec.id))
                if link is None:
                    db.add(DoctorSpecialty(doctor_id=doctor.id, specialty_id=spec.id, is_primary=True))
    db.commit()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # ------------------------------------------------------------------
    # 1. Hospitals (from seed directory v2)
    # ------------------------------------------------------------------
    hospital_map: dict[str, object] = {}
    with open(DATA_DIR / "seed_directory_v2_phase2.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["record_type"].strip() != "hospital":
                continue
            h = db.query(Hospital).filter(Hospital.name == row["hospital_name"].strip()).first()
            if h is None:
                h = Hospital(
                    name=row["hospital_name"].strip(),
                    city="Peshawar",
                    area=None,
                    address=None,
                    contact_phone=None,
                    contact_email=None,
                    approval_status="approved",
                )
                db.add(h)
                db.flush()
            hospital_map[row["hospital_name"].strip()] = h

    # ------------------------------------------------------------------
    # 2. Specialties (unique doctor specialties)
    # ------------------------------------------------------------------
    specialty_map: dict[str, object] = {}
    with open(DATA_DIR / "seed_directory_v2_phase2.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["record_type"].strip() != "doctor":
                continue
            name = row["specialty"].strip()
            if not name:
                continue
            s = db.query(Specialty).filter(Specialty.name == name).first()
            if s is None:
                s = Specialty(name=name, description=None, is_active=True)
                db.add(s)
                db.flush()
            specialty_map[name] = s

    # ------------------------------------------------------------------
    # 3. Doctors + users + doctor-specialty links
    # ------------------------------------------------------------------
    doctor_map: dict[str, object] = {}
    with open(DATA_DIR / "seed_directory_v2_phase2.csv", newline="", encoding="utf-8") as f:
        doctor_rows = [r for r in csv.DictReader(f) if r["record_type"].strip() == "doctor"]

    for row in doctor_rows:
        email = slug_email(row["doctor_name"])
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            user = User(
                email=email,
                hashed_password=hash_password(DEFAULT_PASSWORD),
                full_name=row["doctor_name"].strip(),
                role=UserRole.DOCTOR,
            )
            db.add(user)
            db.flush()

        hospital = hospital_map.get(row["hospital_name"].strip())
        if hospital is None:
            continue

        doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if doctor is None:
            doctor = Doctor(
                user_id=user.id,
                hospital_id=hospital.id,
                full_name=row["doctor_name"].strip(),
                qualification_text=row["qualification"].strip() or None,
                years_experience=None,
                consultation_fee=(
                    float(row["consultation_fee_pkr"]) if row["consultation_fee_pkr"].strip() else None
                ),
                room_number=None,
                bio=None,
                is_verified=parse_bool(row["is_verified"]),
                approval_status=approval_for(row),
            )
            db.add(doctor)
            db.flush()
        else:
            doctor.hospital_id = hospital.id
            doctor.qualification_text = row["qualification"].strip() or None
            doctor.consultation_fee = (
                float(row["consultation_fee_pkr"]) if row["consultation_fee_pkr"].strip() else None
            )
            doctor.is_verified = parse_bool(row["is_verified"])
            doctor.approval_status = approval_for(row)

        db.flush()
        doctor_map[row["doctor_name"].strip()] = doctor

        spec_name = row["specialty"].strip()
        spec = specialty_map.get(spec_name)
        if spec is None:
            continue
        exists = (
            db.query(DoctorSpecialty)
            .filter(DoctorSpecialty.doctor_id == doctor.id, DoctorSpecialty.specialty_id == spec.id)
            .first()
        )
        if exists is None:
            db.add(DoctorSpecialty(doctor_id=doctor.id, specialty_id=spec.id, is_primary=True))

    # ------------------------------------------------------------------
    # 4. Wipe demo-only tables, then synthetic schedules/slots
    # ------------------------------------------------------------------
    db.execute(delete(Appointment))
    db.execute(delete(Patient))
    db.execute(delete(TimeSlot))
    db.execute(delete(Schedule))
    db.execute(delete(KBChunk))
    db.execute(delete(KBDocument))
    db.flush()

    schedule_map: dict[str, object] = {}
    with open(DATA_DIR / "synthetic" / "schedules_demo.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            opd_days = [d.strip() for d in row["opd_days"].split(";") if d.strip()]
            first_day = DAY_MAP.get(opd_days[0], 0) if opd_days else 0
            schedule = Schedule(
                id=uuid.uuid4(),
                hospital_id=hospital_map[row["hospital_name"].strip()].id,
                doctor_id=doctor_map[row["doctor_name"].strip()].id,
                weekday=first_day,
                start_time=parse_time(row["start_time"]),
                end_time=parse_time(row["end_time"]),
                slot_duration_minutes=int(row["slot_duration_minutes"]),
                is_active=True,
            )
            db.add(schedule)
            db.flush()
            schedule_map[row["schedule_id"].strip()] = schedule

    slot_map: dict[str, object] = {}
    with open(DATA_DIR / "synthetic" / "slots_demo.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            slot = TimeSlot(
                id=uuid.uuid4(),
                schedule_id=schedule_map[row["schedule_id"].strip()].id,
                doctor_id=doctor_map[row["doctor_name"].strip()].id,
                hospital_id=hospital_map[row["hospital_name"].strip()].id,
                slot_date=parse_date(row["date"]),
                start_time=parse_time(row["start_time"]),
                end_time=parse_time(row["end_time"]),
                status=row["slot_status"].strip(),
            )
            db.add(slot)
            db.flush()
            slot_map[row["slot_id"].strip()] = slot

    # ------------------------------------------------------------------
    # 5. Patients + users
    # ------------------------------------------------------------------
    patient_map: dict[str, object] = {}
    with open(DATA_DIR / "synthetic" / "patients_demo.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            email = row["email"].strip()
            user = db.query(User).filter(User.email == email).first()
            if user is None:
                user = User(
                    email=email,
                    hashed_password=hash_password(DEFAULT_PASSWORD),
                    full_name=row["full_name"].strip(),
                    role=UserRole.PATIENT,
                )
                db.add(user)
                db.flush()
            patient = Patient(
                id=uuid.uuid4(),
                user_id=user.id,
                city="Peshawar",
                area=None,
                date_of_birth=(
                    datetime.strptime(row["date_of_birth"], "%Y-%m-%d").date()
                    if row["date_of_birth"].strip()
                    else None
                ),
            )
            db.add(patient)
            db.flush()
            patient_map[row["patient_id"].strip()] = patient

    # ------------------------------------------------------------------
    # 6. Appointments
    # ------------------------------------------------------------------
    with open(DATA_DIR / "synthetic" / "appointments_demo.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            patient = patient_map.get(row["patient_id"].strip())
            slot = slot_map.get(row["slot_id"].strip())
            doctor = doctor_map.get(row["doctor_name"].strip())
            hospital = hospital_map.get(row["hospital_name"].strip())
            if not all([patient, slot, doctor, hospital]):
                continue

            appt_dt = datetime.strptime(
                f"{row['appointment_date'].strip()} {row['appointment_time'].strip()}",
                "%Y-%m-%d %H:%M",
            ).replace(tzinfo=timezone.utc)

            status = row["status"].strip()
            cancelled_at = None
            cancellation_reason = None
            if status in ("cancelled", "completed", "no_show"):
                cancelled_at = appt_dt
                cancellation_reason = "demo"

            db.add(
                Appointment(
                    id=uuid.uuid4(),
                    patient_id=patient.id,
                    doctor_id=doctor.id,
                    hospital_id=hospital.id,
                    time_slot_id=slot.id,
                    status=status,
                    booked_by="patient",
                    reason_note=row["visit_reason"].strip() or None,
                    reference_code=f"MC-{row['appointment_id'].split('-')[-1]}",
                    booked_at=appt_dt,
                    cancelled_at=cancelled_at,
                    cancellation_reason=cancellation_reason,
                )
            )

    # ------------------------------------------------------------------
    # 7. Knowledge base documents (register content — honest labels)
    # ------------------------------------------------------------------
    embedder = MockEmbeddingService()
    with open(DATA_DIR / "rag_knowledge_register_v1.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            content = (
                f"Title: {row['title'].strip()}\n"
                f"Condition topic: {row['condition_topic'].strip()}\n"
                f"Related specialty: {row['related_specialty'].strip()}\n"
                f"Source: {row['source'].strip()}\n"
                f"Source URL: {row['source_url'].strip()}\n"
                f"Author: {row['author'].strip()}\n"
                f"Publication date: {row['publication_date'].strip()}\n"
                f"Date accessed: {row['date_accessed'].strip()}\n"
                f"Language: {row['language'].strip()}\n"
                f"Document type: {row['document_type'].strip()}\n"
                f"Credibility score: {row['credibility_score'].strip()}\n"
                f"Credibility basis: {row['credibility_basis'].strip()}\n"
                f"Ingestion status: {row['ingestion_status'].strip()}\n"
                f"\nNotes: {row['notes'].strip()}"
            )
            doc = KBDocument(
                id=uuid.uuid4(),
                hospital_id=None,
                title=row["title"].strip(),
                content=content,
                source_label=row["source"].strip(),
                status="active",
                created_by=None,
            )
            db.add(doc)
            db.flush()
            emb = embedder.embed_text(content)
            db.add(
                KBChunk(
                    id=uuid.uuid4(),
                    document_id=doc.id,
                    chunk_text=content,
                    embedding=json.dumps(emb),
                    chunk_index=0,
                )
            )

    db.commit()

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    print("IMPORT COMPLETE (idempotent)")
    print("Hospitals :", db.scalar(select(func.count(Hospital.id))))
    print("Specialties:", db.scalar(select(func.count(Specialty.id))))
    print("Doctors   :", db.scalar(select(func.count(Doctor.id))))
    print("Schedules :", db.scalar(select(func.count(Schedule.id))))
    print("Slots     :", db.scalar(select(func.count(TimeSlot.id))))
    print("Patients  :", db.scalar(select(func.count(Patient.id))))
    print("Appointments:", db.scalar(select(func.count(Appointment.id))))
    print("KB docs   :", db.scalar(select(func.count(KBDocument.id))))
    print("Default password for all created demo accounts:", DEFAULT_PASSWORD)


if __name__ == "__main__":
    main()