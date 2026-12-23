"""Phase 2 tests: hospital approval workflow, specialty catalogue, doctor
management with hospital data isolation."""
from uuid import uuid4

from sqlalchemy import select

from app.core.security import ROLE_HOSPITAL_STAFF, ROLE_PATIENT, ROLE_SUPER_ADMIN


def _register(client, email, role, name="Test User"):
    """Register through the public API (always a patient), then promote in DB.

    Production registration ignores any client-supplied role, so tests that
    need admin/staff accounts promote the row directly — like the seed script.
    """
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "strong-pass-123", "full_name": name},
    )
    assert r.status_code == 201, r.text
    assert r.json()["role"] == ROLE_PATIENT
    if role != ROLE_PATIENT:
        from app.models.user import User, UserRole
        from tests.conftest import TestSession

        session = TestSession()
        user = session.scalar(select(User).where(User.email == email))
        user.role = UserRole(role)
        session.commit()
        session.close()
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _mark_doctor_verified(doctor_id: str) -> None:
    """Simulate a PM&DC check result (import sets is_verified, approval does not)."""
    import uuid as _uuid

    from app.models.doctor import Doctor
    from tests.conftest import TestSession

    session = TestSession()
    doctor = session.get(Doctor, _uuid.UUID(doctor_id))
    doctor.is_verified = True
    session.commit()
    session.close()


def _create_hospital(client, admin_headers, name="Mock City Hospital — synthetic data"):
    r = client.post(
        "/api/v1/hospitals",
        json={"name": name, "city": "Peshawar", "area": "University Road"},
        headers=admin_headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


def _link_staff_to_hospital(email: str, hospital_id: str) -> None:
    """Directly link an existing staff user to a hospital (invite flow is later)."""
    import uuid as _uuid

    from app.models.hospital import HospitalStaff
    from app.models.user import User
    from tests.conftest import TestSession

    from app.models.user import UserRole

    session = TestSession()
    su = session.scalar(select(User).where(User.email == email))
    su.role = UserRole.HOSPITAL_STAFF
    session.add(HospitalStaff(user_id=su.id, hospital_id=_uuid.UUID(hospital_id)))
    session.commit()
    session.close()


def _login(client, email):
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "strong-pass-123"})
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_hospital_approval_workflow(client):
    admin = _register(client, "admin@example.com", ROLE_SUPER_ADMIN)
    patient = _register(client, "patient@example.com", ROLE_PATIENT)

    hospital = _create_hospital(client, admin)
    assert hospital["approval_status"] == "pending"

    # Not listed publicly while pending
    r = client.get("/api/v1/hospitals", headers=patient)
    assert r.status_code == 200
    assert all(h["id"] != hospital["id"] for h in r.json())

    # Super Admin approves → visible publicly
    r = client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)
    assert r.status_code == 200
    r = client.get("/api/v1/hospitals", headers=patient)
    assert any(h["id"] == hospital["id"] for h in r.json())

    # Patient cannot approve hospitals
    r = client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "rejected"}, headers=patient)
    assert r.status_code == 403


def test_specialty_catalogue(client):
    admin = _register(client, "admin2@example.com", ROLE_SUPER_ADMIN)
    r = client.post("/api/v1/specialties", json={"name": "Cardiology", "description": "Heart care"}, headers=admin)
    assert r.status_code == 201
    r = client.get("/api/v1/specialties")
    assert r.status_code == 200
    assert any(s["name"] == "Cardiology" for s in r.json())


def test_staff_creates_doctor_and_public_visibility(client):
    admin = _register(client, "admin3@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Hospital A — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    spec = client.post("/api/v1/specialties", json={"name": "Orthopedics"}, headers=admin).json()

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff2@example.com", "password": "strong-pass-123", "full_name": "Staff Two", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staff2@example.com", hospital["id"])
    staff = _login(client, "staff2@example.com")

    # Staff creates a doctor inside their own hospital
    r = client.post(
        "/api/v1/doctors",
        json={
            "email": "dr.ahmad@example.test",
            "password": "doctor-pass-123",
            "full_name": "Dr. Ahmad (synthetic)",
            "qualification_text": "MBBS (synthetic record)",
            "specialty_ids": [spec["id"]],
            "primary_specialty_id": spec["id"],
        },
        headers=staff,
    )
    assert r.status_code == 201, r.text
    doctor = r.json()
    assert doctor["hospital_id"] == hospital["id"]
    assert doctor["approval_status"] == "pending"

    # Pending doctor not publicly visible
    patient = _register(client, "patient2@example.com", ROLE_PATIENT)
    r = client.get(f"/api/v1/doctors/{doctor['id']}", headers=patient)
    assert r.status_code == 404

    # Approval must NOT fabricate PM&DC verification
    r = client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)
    assert r.status_code == 400, r.text

    # After a PM&DC check marks the doctor verified, admin approval succeeds
    _mark_doctor_verified(doctor["id"])
    r = client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)
    assert r.status_code == 200 and r.json()["is_verified"] is True

    # Public list filtered by specialty finds the doctor
    r = client.get("/api/v1/doctors", params={"specialty_id": spec["id"]}, headers=patient)
    assert any(d["id"] == doctor["id"] for d in r.json())

    # Patient cannot approve doctors
    r = client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "rejected"}, headers=patient)
    assert r.status_code == 403


def test_doctor_data_isolation_between_hospitals(client):
    admin = _register(client, "admin5@example.com", ROLE_SUPER_ADMIN)
    hospital_a = _create_hospital(client, admin, name="Isolation A — synthetic")
    hospital_b = _create_hospital(client, admin, name="Isolation B — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital_a['id']}/status", json={"approval_status": "approved"}, headers=admin)
    client.patch(f"/api/v1/hospitals/{hospital_b['id']}/status", json={"approval_status": "approved"}, headers=admin)

    for email in ("staffa@example.com", "staffb@example.com"):
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "strong-pass-123", "full_name": email, "role": ROLE_HOSPITAL_STAFF},
        )
    _link_staff_to_hospital("staffa@example.com", hospital_a["id"])
    _link_staff_to_hospital("staffb@example.com", hospital_b["id"])
    staff_a = _login(client, "staffa@example.com")
    staff_b = _login(client, "staffb@example.com")

    r = client.post(
        "/api/v1/doctors",
        json={"email": "dr.isolated@example.test", "password": "doctor-pass-123", "full_name": "Dr. Iso"},
        headers=staff_a,
    )
    assert r.status_code == 201, r.text
    doctor = r.json()

    # Hospital B staff cannot see or update hospital A's doctor (404, not 403 — no existence leak)
    assert client.get(f"/api/v1/doctors/{doctor['id']}", headers=staff_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/doctors/{doctor['id']}",
            json={"bio": "attack"},
            headers=staff_b,
        ).status_code
        == 404
    )
    # Own-hospital staff can update
    assert client.patch(f"/api/v1/doctors/{doctor['id']}", json={"bio": "ok"}, headers=staff_a).status_code == 200


def test_unknown_specialty_rejected(client):
    admin = _register(client, "admin4@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Hospital C — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff3@example.com", "password": "strong-pass-123", "full_name": "S3", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staff3@example.com", hospital["id"])
    staff = _login(client, "staff3@example.com")

    r = client.post(
        "/api/v1/doctors",
        json={"email": "dr.x@example.test", "password": "doctor-pass-123", "full_name": "Dr. X", "specialty_ids": [str(uuid4())]},
        headers=staff,
    )
    assert r.status_code == 400


def test_approved_but_unverified_doctor_hidden_from_public(client):
    """Regression test (Fix B): approved-but-unverified doctors must never appear publicly."""
    from app.models.doctor import Doctor
    from tests.conftest import TestSession

    admin = _register(client, "admin-vis@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Visibility Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff-vis@example.com", "password": "strong-pass-123", "full_name": "Staff Vis", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staff-vis@example.com", hospital["id"])
    staff = _login(client, "staff-vis@example.com")

    unverified = client.post(
        "/api/v1/doctors",
        json={"email": "dr.unverified@example.test", "password": "doctor-pass-123", "full_name": "Dr. Unverified"},
        headers=staff,
    ).json()
    verified = client.post(
        "/api/v1/doctors",
        json={"email": "dr.verified@example.test", "password": "doctor-pass-123", "full_name": "Dr. Verified"},
        headers=staff,
    ).json()

    # Simulate legacy bug: approval_status='approved' while is_verified=False
    session = TestSession()
    u_doc = session.get(Doctor, __import__("uuid").UUID(unverified["id"]))
    u_doc.approval_status = "approved"
    u_doc.is_verified = False
    v_doc = session.get(Doctor, __import__("uuid").UUID(verified["id"]))
    v_doc.approval_status = "approved"
    v_doc.is_verified = True
    session.commit()
    session.close()

    patient = _register(client, "patient-vis@example.com", ROLE_PATIENT)
    public_list = client.get("/api/v1/doctors", headers=patient).json()
    public_ids = {d["id"] for d in public_list}
    assert verified["id"] in public_ids
    assert unverified["id"] not in public_ids

    assert client.get(f"/api/v1/doctors/{verified['id']}", headers=patient).status_code == 200
    assert client.get(f"/api/v1/doctors/{unverified['id']}", headers=patient).status_code == 404

    # Hospital staff still sees both doctors in their own hospital
    staff_list = client.get("/api/v1/doctors", headers=staff).json()
    staff_ids = {d["id"] for d in staff_list}
    assert unverified["id"] in staff_ids and verified["id"] in staff_ids


def test_import_never_auto_approves_unverified_doctor(db_session, tmp_path):
    """Fix A: import_complete_data must set unverified doctors to pending, never approved."""
    import csv
    from app.models.doctor import Doctor
    from scripts.import_complete_data import run_import

    with open(tmp_path / "hospitals.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["hospital_name", "scope", "source_url", "date_accessed", "collection_method", "doctor_count", "notes"])
        w.writerow(["Test Teaching Hospital", "original_7", "https://example.edu", "2026-12-11", "official", "2", ""])

    with open(tmp_path / "specialties_catalogue.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["specialty_canonical", "aliases", "routing", "doctor_count"])
        w.writerow(["ENT", "", "routing", "2"])

    with open(tmp_path / "doctors_all93.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "doctor_name", "hospital_name", "specialty_original", "specialty_canonical",
            "specialty_routing", "qualification", "pmdc_registration_number", "consultation_fee_pkr",
            "opd_days", "opd_timings", "source_url", "date_accessed", "collection_method",
            "is_verified", "approval_status_recommended", "batch", "notes",
        ])
        w.writerow([
            "Dr. Unverified Import", "Test Teaching Hospital", "ENT", "ENT", "routing",
            "MBBS", "", "", "", "", "https://example.edu", "2026-12-11", "official",
            "false", "", "test", "",
        ])
        w.writerow([
            "Dr. Verified Import", "Test Teaching Hospital", "ENT", "ENT", "routing",
            "MBBS, FCPS", "12345-P", "", "", "", "https://example.edu", "2026-12-11", "official",
            "true", "approved", "test", "",
        ])

    run_import(db_session, tmp_path, include_synthetic=False, include_kb=False)
    unv = db_session.scalar(select(Doctor).where(Doctor.full_name == "Dr. Unverified Import"))
    ver = db_session.scalar(select(Doctor).where(Doctor.full_name == "Dr. Verified Import"))
    assert unv is not None and unv.is_verified is False and unv.approval_status == "pending"
    assert ver is not None and ver.is_verified is True and ver.approval_status == "approved"


def test_include_pending_requires_super_admin(client):
    """Regression: pending hospitals are internal, not public via a query flag."""
    admin = _register(client, "admin-pending@example.com", ROLE_SUPER_ADMIN)
    patient = _register(client, "patient-pending@example.com", ROLE_PATIENT)
    hospital = _create_hospital(client, admin, name="Pending Only — synthetic")

    assert client.get("/api/v1/hospitals", params={"include_pending": True}).status_code == 403
    assert (
        client.get("/api/v1/hospitals", params={"include_pending": True}, headers=patient).status_code
        == 403
    )
    r = client.get("/api/v1/hospitals", params={"include_pending": True}, headers=admin)
    assert r.status_code == 200
    assert any(h["id"] == hospital["id"] for h in r.json())
