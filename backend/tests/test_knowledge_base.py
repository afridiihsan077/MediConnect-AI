"""Phase 6 tests: KB ingest/search, RAG answers with citations, scope guard,
and mock notifications."""
from app.api.v1.routes.knowledge_base import _mock_email, _mock_reminder
from app.core.security import ROLE_SUPER_ADMIN
from app.services.embedding import MockEmbeddingService
from tests.test_hospitals_doctors import _create_hospital, _register


def _ingest(client, admin_headers, title, content, label, hospital_id=None):
    payload = {"title": title, "content": content, "source_label": label}
    if hospital_id:
        payload["hospital_id"] = hospital_id
    r = client.post("/api/v1/knowledge/documents", json=payload, headers=admin_headers)
    assert r.status_code == 201, r.text
    return r.json()


def test_kb_ingest_and_status_flow(client):
    admin = _register(client, "admin-kb@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="KB Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    doc = _ingest(client, admin,
        "When to seek emergency care",
        "Chest pain that spreads to the arm or jaw, difficulty breathing, and sudden weakness on one side of the body are emergency warning signs. Seek immediate medical attention if these occur.",
        "Ministry of Health Guidance")
    assert doc["title"] == "When to seek emergency care"

    # Status update works
    r = client.patch(f"/api/v1/knowledge/documents/{doc['id']}", json={"status": "retired"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "retired"

    # Retired docs are not listed by default (we list all here — checking status field reflects)
    r = client.get("/api/v1/knowledge/documents", headers=admin)
    assert any(d["id"] == doc["id"] and d["status"] == "retired" for d in r.json())


def test_rag_answer_with_citations(client):
    admin = _register(client, "admin-rag@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="RAG Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    _ingest(client, admin,
        "Fever guidance",
        "A fever above 39°C in an adult, or any fever in an infant under 3 months, warrants medical evaluation.",
        "Clinical Reference")
    _ingest(client, admin,
        "Flu prevention",
        "Annual influenza vaccination and hand hygiene reduce the risk of seasonal flu.",
        "Prevention Guide")

    patient = _register(client, "u-rag@example.com", "patient")
    r = client.post("/api/v1/knowledge/ask", json={"question": "What fever temperature warrants medical evaluation?"}, headers=patient)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["scope_guard"] == "ok"
    assert "39" in body["answer"] or "fever" in body["answer"].lower()
    assert len(body["citations"]) >= 1
    assert body["citations"][0]["source_label"] == "Clinical Reference"


def test_rag_scope_guard_refused(client):
    patient = _register(client, "u-scope@example.com", "patient")
    r = client.post("/api/v1/knowledge/ask", json={"question": "what dosage of paracetamol should I take for fever?"}, headers=patient)
    assert r.status_code == 200
    body = r.json()
    assert body["scope_guard"] == "refused"
    assert body["citations"] == []


def test_embedding_similarity(client):
    emb = MockEmbeddingService(dim=64)
    v1 = emb.embed_text("fever temperature warrants medical evaluation")
    v2 = emb.embed_text("fever temperature warrants medical evaluation")  # identical
    v3 = emb.embed_text("hospital appointment booking procedure")  # different
    from app.services.rag import _cosine
    sim_same = _cosine(v1, v2)
    sim_diff = _cosine(v1, v3)
    assert sim_same > sim_diff


def test_mock_notifications(client):
    _mock_email.sent.clear()
    _mock_reminder.jobs.clear()

    user = _register(client, "notif-user@example.com", "patient")

    r = client.post("/api/v1/notifications/send-email", json={
        "to": "patient@example.com", "subject": "Booking confirmed", "body": "Your appointment is booked."
    }, headers=user)
    assert r.status_code == 202
    assert r.json()["mock_mode"] is True

    r = client.post("/api/v1/notifications/reminders/appointment", json={
        "appointment_id": "appt-1", "patient_email": "patient@example.com", "when_iso": "2026-12-01T10:00:00Z"
    }, headers=user)
    assert r.status_code == 202
    assert r.json()["mock_mode"] is True

    assert len(_mock_email.sent) == 1
    assert _mock_email.sent[0].to == "patient@example.com"
    assert len(_mock_reminder.jobs) == 1
