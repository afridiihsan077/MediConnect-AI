"""Dev seed for MediConnect AI - hospital, doctor, schedule, slots + demo users + KB docs.

Idempotent: safe to re-run (uses get-or-create via email).
Run from backend/:  .venv/Scripts/python scripts/seed_dev.py
"""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select, text

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.db.base import Base
from app.models.user import User, UserRole
from app.models.hospital import Hospital, HospitalStaff
from app.models.doctor import Doctor, DoctorSpecialty, Specialty
from app.models.scheduling import Schedule, TimeSlot
from app.models.knowledge_base import KBDocument


def get_or_create_user(db, email, password, full_name, role):
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, hashed_password=hash_password(password),
                    full_name=full_name, role=role)
        db.add(user)
        db.flush()
    return user


def main() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # ---------- users ----------
    admin = get_or_create_user(db, "admin@example.com", "Admin1234!", "MediConnect Admin", UserRole.SUPER_ADMIN)
    staff_user = get_or_create_user(db, "staff@example.com", "Staff1234!", "Reception Staff", UserRole.HOSPITAL_STAFF)
    doctor_user = get_or_create_user(db, "drrahim@example.com", "Doctor1234!", "Dr. Rahim", UserRole.DOCTOR)
    patient_user = get_or_create_user(db, "patient@example.com", "Patient1234!", "Ali Patient", UserRole.PATIENT)

    # ---------- hospital ----------
    hospital = db.scalar(select(Hospital).where(Hospital.name == "City Care Hospital Peshawar"))
    if hospital is None:
        hospital = Hospital(name="City Care Hospital Peshawar", city="Peshawar", area="Hayatabad",
                            address="45 Hayatabad Rd, Peshawar", contact_phone="091-1234567",
                            contact_email="info@citycare.local", approval_status="approved")
        db.add(hospital)
        db.flush()
    # staff links (idempotent)
    for user, designation in [(staff_user, "Reception"), (doctor_user, "Attending Physician")]:
        exists = db.scalar(select(HospitalStaff).where(HospitalStaff.user_id == user.id,
                                                       HospitalStaff.hospital_id == hospital.id))
        if exists is None:
            db.add(HospitalStaff(user_id=user.id, hospital_id=hospital.id, designation=designation))

    # ---------- specialties ----------
    specs_data = [
        ("General Medicine", "Primary care and non-emergency internal medicine"),
        ("Emergency Medicine", "Acute and urgent care"),
        ("Dermatology", "Skin, hair and nail conditions"),
        ("ENT", "Ear, nose, throat disorders"),
    ]
    spec_objs = []
    for name, desc in specs_data:
        spec = db.scalar(select(Specialty).where(Specialty.name == name))
        if spec is None:
            spec = Specialty(name=name, description=desc)
            db.add(spec)
            db.flush()
        spec_objs.append(spec)

    # ---------- doctor ----------
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == doctor_user.id))
    if doctor is None:
        doctor = Doctor(user_id=doctor_user.id, hospital_id=hospital.id,
                        full_name="Dr. Rahim Khan",
                        qualification_text="MBBS, FCPS (Medicine)", years_experience=12,
                        consultation_fee=1500.0, room_number="Room 12",
                        bio="General medicine physician with 12 years of practice.",
                        is_verified=True, approval_status="approved")
        db.add(doctor)
        db.flush()
    # doctor-specialty link (idempotent)
    gm = db.scalar(select(Specialty).where(Specialty.name == "General Medicine"))
    exists = db.scalar(select(DoctorSpecialty).where(DoctorSpecialty.doctor_id == doctor.id,
                                                     DoctorSpecialty.specialty_id == gm.id))
    if exists is None:
        db.add(DoctorSpecialty(doctor_id=doctor.id, specialty_id=gm.id, is_primary=True))

    # ---------- schedules (weekly, Wednesday 09:00-13:00) ----------
    # Get-or-create: reuse existing schedule if one already exists for this
    # doctor/weekday/start_time, else create new (avoids UNIQUE constraint).
    sched_start = datetime.strptime("09:00", "%H:%M").time()
    sched_end = datetime.strptime("13:00", "%H:%M").time()
    schedule = db.scalar(
        select(Schedule).where(
            Schedule.doctor_id == doctor.id,
            Schedule.weekday == 2,
            Schedule.start_time == sched_start,
        )
    )
    if schedule is None:
        schedule = Schedule(
            hospital_id=hospital.id, doctor_id=doctor.id, weekday=2,  # Wednesday
            start_time=sched_start,
            end_time=sched_end,
            slot_duration_minutes=30, is_active=True,
        )
        db.add(schedule)
    else:
        schedule.is_active = True
        schedule.end_time = sched_end
    db.flush()

    # ---------- slots: generate for next 4 Wednesdays ----------
    # Remove old available slots for this doctor so we regenerate fresh
    today = date.today()
    for slot in db.scalars(select(TimeSlot).where(TimeSlot.doctor_id == doctor.id,
                                                  TimeSlot.slot_date >= today)):
        db.delete(slot)

    day = today
    wednesdays_found = 0
    while wednesdays_found < 4:
        if day.weekday() == 2:  # Wednesday
            start_t, end_t = schedule.start_time, schedule.end_time
            cur = datetime.combine(day, start_t)
            end_dt = datetime.combine(day, end_t)
            while cur + timedelta(minutes=30) <= end_dt:
                db.add(TimeSlot(
                    schedule_id=schedule.id, doctor_id=doctor.id, hospital_id=hospital.id,
                    slot_date=day, start_time=cur.time(), end_time=(cur + timedelta(minutes=30)).time(),
                    status="available",
                ))
                cur += timedelta(minutes=30)
            wednesdays_found += 1
        day += timedelta(days=1)

    # ---------- knowledge base documents ----------
    kb_docs = [
        KBDocument(title="Fever guidance for adults",
                   content="A fever is a temporary increase in body temperature, often due to infection. "
                           "See a doctor if fever exceeds 39°C (102°F), lasts more than 3 days, or is "
                           "accompanied by severe headache, stiff neck, rash, or difficulty breathing.",
                   source_label="Clinical Guidelines", hospital_id=hospital.id),
        KBDocument(title="Chest pain warning signs",
                   content="Chest pain, pressure, or discomfort that spreads to the arm, jaw, or back — "
                           "especially with shortness of breath, nausea, or sweating — may indicate a heart "
                           "attack. Call emergency services immediately.",
                   source_label="Emergency Care Protocol", hospital_id=hospital.id),
        KBDocument(title="Common cold vs flu",
                   content="Cold symptoms (runny nose, sneezing, mild sore throat) develop gradually. "
                           "Flu symptoms (fever, body aches, chills, fatigue) come on suddenly and are more severe. "
                           "Rest, fluids, and over-the-counter relief usually suffice; see a doctor if symptoms worsen.",
                   source_label="Primary Care Handbook", hospital_id=hospital.id),
        KBDocument(title="When to seek emergency care",
                   content="Seek immediate care for: difficulty breathing, chest pain, severe bleeding, "
                           "loss of consciousness, signs of stroke (face drooping, arm weakness, speech "
                           "difficulty), or severe allergic reactions.",
                   source_label="Triage Reference", hospital_id=hospital.id),
    ]
    for doc in kb_docs:
        exists = db.scalar(select(KBDocument).where(KBDocument.title == doc.title,
                                                    KBDocument.hospital_id == hospital.id))
        if exists is None:
            db.add(doc)

    db.commit()

    n_slots = db.scalar(select(func.count(TimeSlot.id)))
    n_kb = db.scalar(select(func.count(KBDocument.id)))
    print("SEED OK (idempotent)")
    print("Admin   : admin@example.com / Admin1234!")
    print("Staff   : staff@example.com / Staff1234!")
    print("Doctor  : drrahim@example.com / Doctor1234!")
    print("Patient : patient@example.com / Patient1234!")
    print(f"Hospital: {hospital.id}")
    print(f"DoctorId: {doctor.id}")
    print(f"Slots   : {n_slots} available (next 4 Wednesdays)")
    print(f"KB docs : {n_kb}")


if __name__ == "__main__":
    main()
