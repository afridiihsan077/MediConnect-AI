"""Phase 3 tests: schedules, slot generation, booking, cancellation, and
double-booking prevention (unique-constraint backstop, docs/04 §5.5)."""
from datetime import date, timedelta

from sqlalchemy import select

from app.core.security import ROLE_HOSPITAL_STAFF, ROLE_PATIENT, ROLE_SUPER_ADMIN
from tests.test_hospitals_doctors import _create_hospital, _link_staff_to_hospital, _login, _mark_doctor_verified, _register


def _setup_doctor_with_slots(client, tag: str):
    """Admin + hospital + staff + approved doctor + one week of slots. Returns helpers."""
    admin = _register(client, f"admin-{tag}@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name=f"Booking {tag} — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post(
        "/api/v1/auth/register",
        json={"email": f"staff-{tag}@example.com", "password": "strong-pass-123", "full_name": "Staff", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital(f"staff-{tag}@example.com", hospital["id"])
    staff = _login(client, f"staff-{tag}@example.com")

    doctor = client.post(
        "/api/v1/doctors",
        json={"email": f"dr-{tag}@example.test", "password": "doctor-pass-123", "full_name": f"Dr. {tag}"},
        headers=staff,
    ).json()
    _mark_doctor_verified(doctor["id"])
    client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)

    # Monday morning schedule
    r = client.post(
        "/api/v1/schedules",
        json={"doctor_id": doctor["id"], "weekday": 0, "start_time": "09:00:00", "end_time": "12:00:00", "slot_duration_minutes": 30},
        headers=staff,
    )
    assert r.status_code == 201, r.text

    next_monday = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7)
    r = client.post(
        "/api/v1/schedules/generate-slots",
        json={"doctor_id": doctor["id"], "from_date": str(next_monday), "to_date": str(next_monday + timedelta(days=6))},
        headers=staff,
    )
    assert r.status_code == 200, r.text
    slots = [s for s in r.json() if s["slot_date"] == str(next_monday)]
    assert len(slots) == 6  # 3h / 30min

    return {"admin": admin, "staff": staff, "doctor": doctor, "slots": slots, "next_monday": str(next_monday)}


def test_slot_generation_and_listing(client):
    ctx = _setup_doctor_with_slots(client, "gen")
    patient = _register(client, "patient-gen@example.com", ROLE_PATIENT)

    r = client.get("/api/v1/appointments/slots", params={"doctor_id": ctx["doctor"]["id"], "day": ctx["next_monday"]}, headers=patient)
    assert r.status_code == 200
    assert len(r.json()) == 6
    assert all(s["status"] == "available" for s in r.json())

    # Regenerating is idempotent — no duplicate slots
    r = client.post(
        "/api/v1/schedules/generate-slots",
        json={"doctor_id": ctx["doctor"]["id"], "from_date": ctx["next_monday"], "to_date": ctx["next_monday"]},
        headers=ctx["staff"],
    )
    assert r.status_code == 200
    r = client.get("/api/v1/appointments/slots", params={"doctor_id": ctx["doctor"]["id"], "day": ctx["next_monday"]}, headers=patient)
    assert len(r.json()) == 6


def test_book_cancel_rebook_flow(client):
    ctx = _setup_doctor_with_slots(client, "flow")
    patient = _register(client, "patient-flow@example.com", ROLE_PATIENT)
    slot_id = ctx["slots"][0]["id"]

    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id, "reason_note": "Chest pain (test)"}, headers=patient)
    assert r.status_code == 201, r.text
    appt = r.json()
    assert appt["status"] == "booked"
    assert appt["reference_code"].startswith("MC-")
    # Joined display fields: patient sees who/where/when, not just IDs
    assert appt["doctor_name"] == "Dr. flow"
    assert appt["hospital_name"] == "Booking flow — synthetic"
    assert appt["slot_date"] == ctx["next_monday"]
    assert appt["slot_start_time"] == "09:00:00"
    assert appt["slot_end_time"] == "09:30:00"

    # Slot no longer available to other patients
    r = client.get("/api/v1/appointments/slots", params={"doctor_id": ctx["doctor"]["id"], "day": ctx["next_monday"]}, headers=patient)
    assert all(s["id"] != slot_id for s in r.json())

    # Second booking attempt on same slot → 409
    other = _register(client, "patient-flow2@example.com", ROLE_PATIENT)
    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id}, headers=other)
    assert r.status_code == 409

    # Patient sees their appointment
    r = client.get("/api/v1/appointments", headers=patient)
    mine = [a for a in r.json() if a["id"] == appt["id"]]
    assert len(mine) == 1
    assert mine[0]["doctor_name"] == "Dr. flow"
    assert mine[0]["slot_date"] == ctx["next_monday"]

    # Cancel → slot returns to available
    r = client.post(f"/api/v1/appointments/{appt['id']}/cancel", json={"reason": "feeling better"}, headers=patient)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    r = client.get("/api/v1/appointments/slots", params={"doctor_id": ctx["doctor"]["id"], "day": ctx["next_monday"]}, headers=patient)
    assert any(s["id"] == slot_id and s["status"] == "available" for s in r.json())

    # Other patient can now book it
    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id}, headers=other)
    assert r.status_code == 201

    # Patient cannot cancel someone else's appointment
    r = client.post(f"/api/v1/appointments/{r.json()['id']}/cancel", json={}, headers=patient)
    assert r.status_code == 403


def test_staff_cannot_book_and_past_date_rejected(client):
    ctx = _setup_doctor_with_slots(client, "authz")
    staff = ctx["staff"]
    r = client.post("/api/v1/appointments", json={"time_slot_id": ctx["slots"][0]["id"]}, headers=staff)
    assert r.status_code == 403  # staff cannot self-book

    # Create a slot in the past directly in DB and try to book it
    from app.models.scheduling import TimeSlot
    from tests.conftest import TestSession

    session = TestSession()
    past_slot = TimeSlot(
        doctor_id=__import__("uuid").UUID(ctx["doctor"]["id"]),
        hospital_id=__import__("uuid").UUID(ctx["doctor"]["hospital_id"]),
        slot_date=date.today() - timedelta(days=1),
        start_time=__import__("datetime").time(9, 0),
        end_time=__import__("datetime").time(9, 30),
    )
    session.add(past_slot)
    session.commit()
    past_id = past_slot.id
    session.close()

    patient = _register(client, "patient-authz@example.com", ROLE_PATIENT)
    r = client.post("/api/v1/appointments", json={"time_slot_id": str(past_id)}, headers=patient)
    assert r.status_code == 400


def test_earlier_today_slot_not_listed_or_bookable(client):
    """A slot earlier today (Asia/Karachi wall-clock) is already past.

    Regression: the past check compared only the UTC date, so this
    morning's slots stayed listed and bookable all afternoon.
    """
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    from app.models.scheduling import TimeSlot
    from tests.conftest import TestSession

    ctx = _setup_doctor_with_slots(client, "todaypast")
    today_local = datetime.now(ZoneInfo("Asia/Karachi")).date()

    session = TestSession()
    early_slot = TimeSlot(
        doctor_id=__import__("uuid").UUID(ctx["doctor"]["id"]),
        hospital_id=__import__("uuid").UUID(ctx["doctor"]["hospital_id"]),
        slot_date=today_local,
        start_time=time(0, 0),
        end_time=time(0, 30),
    )
    session.add(early_slot)
    session.commit()
    early_id = str(early_slot.id)
    session.close()

    patient = _register(client, "patient-todaypast@example.com", ROLE_PATIENT)
    r = client.get(
        "/api/v1/appointments/slots",
        params={"doctor_id": ctx["doctor"]["id"], "day": str(today_local)},
        headers=patient,
    )
    assert r.status_code == 200
    assert all(s["id"] != early_id for s in r.json())

    r = client.post("/api/v1/appointments", json={"time_slot_id": early_id}, headers=patient)
    assert r.status_code == 400


def test_double_booking_unique_backstop(client):
    """The partial unique index is the final defense (docs/04 §5.2, §5.5).

    Even if the slot is wrongly flipped back to 'available' (simulating a lost
    race or bug), a second ACTIVE appointment for the same slot must be
    rejected by the database. True parallel-request races are re-verified
    against PostgreSQL per docs/08 §concurrency; the in-memory SQLite engine
    shares one connection, so threaded HTTP calls cannot prove more here.
    """
    import uuid as uuid_mod

    from app.models.scheduling import Appointment, TimeSlot
    from tests.conftest import TestSession

    ctx = _setup_doctor_with_slots(client, "race")
    slot_id = ctx["slots"][1]["id"]

    patient_a = _register(client, "racer-a@example.com", ROLE_PATIENT)
    patient_b = _register(client, "racer-b@example.com", ROLE_PATIENT)

    # First booking succeeds
    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id}, headers=patient_a)
    assert r.status_code == 201, r.text

    # Simulate a race/bug: force the slot back to 'available' in the DB
    session = TestSession()
    slot = session.get(TimeSlot, uuid_mod.UUID(slot_id))
    slot.status = "available"
    session.commit()
    session.close()

    # Second booking must still fail — DB unique backstop fires on commit
    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id}, headers=patient_b)
    assert r.status_code == 409

    # Exactly one active appointment row for this slot
    session = TestSession()
    rows = list(
        session.scalars(
            select(Appointment).where(Appointment.time_slot_id == uuid_mod.UUID(slot_id))
        )
    )
    session.close()
    assert len(rows) == 1
