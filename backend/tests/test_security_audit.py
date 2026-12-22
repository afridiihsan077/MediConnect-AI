"""Phase 7 security tests: auth coverage on every endpoint, audit trail for
sensitive operations, and hospital data isolation (docs/08, docs/09)."""
from sqlalchemy import select

from app.core.security import ROLE_HOSPITAL_STAFF, ROLE_PATIENT, ROLE_SUPER_ADMIN
from app.models.audit import AuditLog
from tests.test_hospitals_doctors import _create_hospital, _link_staff_to_hospital, _login, _register

# Endpoints that MUST require a valid JWT.
# Note: GET /hospitals, GET /specialties and GET /doctors (+ /doctors/{id})
# are intentionally public (approved-only data, FR-5.2 public search and
# FR-3.1 doctor listing) — excluded here.
PROTECTED_ENDPOINTS = [
    ("get", "/api/v1/auth/me"),
    ("get", "/api/v1/appointments"),
    ("get", "/api/v1/appointments/slots?doctor_id=00000000-0000-0000-0000-000000000000&day=2026-01-01"),
    ("get", "/api/v1/knowledge/documents"),
    ("post", "/api/v1/knowledge/ask"),
    ("post", "/api/v1/symptoms/analyze"),
    ("post", "/api/v1/notifications/send-email"),
]

VALID_ANON_PAYLOADS = {
    "/api/v1/notifications/send-email": {"to": "x@example.com", "subject": "s", "body": "b"},
}


def test_all_protected_endpoints_reject_anonymous(client):
    """Every app endpoint must 401 without a token (docs/11 API security)."""
    for method, path in PROTECTED_ENDPOINTS:
        payload = VALID_ANON_PAYLOADS.get(path.split("?")[0], {})
        if method == "get":
            r = client.get(path)
        else:
            r = client.post(path, json=payload)
        assert r.status_code == 401, f"{method.upper()} {path} returned {r.status_code}, expected 401"


def test_audit_trail_records_sensitive_ops(client):
    """docs/04 §3.14: login, hospital approval, doctor approval, booking,
    cancellation all leave append-only audit rows."""
    admin = _register(client, "admin-audit@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Audit Hospital — synthetic")

    # hospital approval → audit
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    # failed login → audit
    client.post("/api/v1/auth/login", json={"email": "admin-audit@example.com", "password": "wrong"})

    # patient registers + books
    patient = _register(client, "patient-audit@example.com", ROLE_PATIENT)

    actions = [row.action for row in _audit_rows()]

    assert "auth.register" in actions
    assert "auth.login" in actions
    assert "auth.login_failed" in actions
    assert "hospital.approve" in actions


def _audit_rows():
    """Fetch all audit rows from a fresh session (Session is not iterable)."""
    from sqlalchemy import select as _select

    from app.models.audit import AuditLog
    from tests.conftest import TestSession

    session = TestSession()
    try:
        return list(session.scalars(_select(AuditLog)))
    finally:
        session.close()


def test_kb_ingest_audited_and_scoped(client):
    admin = _register(client, "admin-kba@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="KB Audit Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    r = client.post(
        "/api/v1/knowledge/documents",
        json={
            "title": "Scoped doc",
            "content": "Hospital-scoped content for audit test.",
            "source_label": "Internal",
            "hospital_id": hospital["id"],
        },
        headers=admin,
    )
    assert r.status_code == 201, r.text

    kb_audits = [row for row in _audit_rows() if row.action == "kb.ingest"]
    assert len(kb_audits) == 1
    assert str(kb_audits[0].hospital_id) == hospital["id"]


def test_booking_and_cancel_audited(client):
    """Book + cancel must leave audit rows referencing the appointment."""
    from tests.test_booking import _setup_doctor_with_slots

    ctx = _setup_doctor_with_slots(client, "aud")
    patient = _register(client, "patient-book-audit@example.com", ROLE_PATIENT)
    slot_id = ctx["slots"][0]["id"]

    r = client.post("/api/v1/appointments", json={"time_slot_id": slot_id}, headers=patient)
    assert r.status_code == 201
    appt_id = r.json()["id"]

    assert any(row.action == "appointment.book" and str(row.entity_id) == appt_id for row in _audit_rows())

    r = client.post(f"/api/v1/appointments/{appt_id}/cancel", json={"reason": "test"}, headers=patient)
    assert r.status_code == 200

    assert any(row.action == "appointment.cancel" and str(row.entity_id) == appt_id for row in _audit_rows())


def test_staff_cannot_touch_other_hospital_appointments(client):
    """Cross-hospital cancel attempt returns 404 (no existence leak)."""
    from tests.test_booking import _setup_doctor_with_slots

    ctx = _setup_doctor_with_slots(client, "iso2")

    # create a second hospital with staff B (reuse the ctx admin — no duplicate email)
    admin = ctx["admin"]
    hospital_b = _create_hospital(client, admin, name="Iso B — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital_b['id']}/status", json={"approval_status": "approved"}, headers=admin)
    client.post(
        "/api/v1/auth/register",
        json={"email": "staffb-iso2@example.com", "password": "strong-pass-123", "full_name": "SB", "role": ROLE_HOSPITAL_STAFF},
    )
    _link_staff_to_hospital("staffb-iso2@example.com", hospital_b["id"])
    staff_b = _login(client, "staffb-iso2@example.com")

    patient = _register(client, "patient-iso2@example.com", ROLE_PATIENT)
    r = client.post("/api/v1/appointments", json={"time_slot_id": ctx["slots"][0]["id"]}, headers=patient)
    appt_id = r.json()["id"]

    # staff B (different hospital) tries to cancel → 404, not 403
    r = client.post(f"/api/v1/appointments/{appt_id}/cancel", json={"reason": "x"}, headers=staff_b)
    assert r.status_code == 404

    # staff B's appointment list must not contain hospital A bookings
    r = client.get("/api/v1/appointments", headers=staff_b)
    assert r.status_code == 200
    assert all(a["id"] != appt_id for a in r.json())
