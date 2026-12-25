"""Tests for Phase 4 (ranking engine) + Phase 5 (symptom analysis)."""
from app.core.security import ROLE_PATIENT, ROLE_SUPER_ADMIN
from app.services.ranking import rank_doctors
from app.services.symptoms import MockSymptomProvider, detect_emergency
from tests.test_hospitals_doctors import _create_hospital, _link_staff_to_hospital, _login, _mark_doctor_verified, _register


def test_ranking_deterministic_and_missing_data_not_negative():
    """docs/05 §3.2–3.3: deterministic order; missing data never penalizes."""
    a = dict(
        doctor_id="d1", full_name="Dr. Alpha",
        years_experience=10, open_slots_next_7d=5,
        hospital_city="Peshawar", hospital_area="University Road",
        consultation_fee=3000, avg_rating=4.5, rating_count=20,
    )
    b = dict(doctor_id="d2", full_name="Dr. Beta",
        years_experience=None, open_slots_next_7d=0,
        hospital_city="Peshawar", hospital_area="Hayatabad",
        consultation_fee=None, avg_rating=None, rating_count=0,
    )
    results = rank_doctors([_cand(a), _cand(b)], wanted_city="Peshawar", wanted_area=None)

    # deterministic ordering
    results2 = rank_doctors([_cand(a), _cand(b)], wanted_city="Peshawar", wanted_area=None)
    assert [r.candidate.full_name for r in results] == [r.candidate.full_name for r in results2]

    # New/less-data doctor (Beta) must not be penalized below Alpha solely due to NULL fields
    names = [r.candidate.full_name for r in results]
    assert names[0] == "Dr. Alpha", names  # Alpha has more distinguishing signal
    assert names[1] == "Dr. Beta"
    beta = [r for r in results if r.candidate.full_name == "Dr. Beta"][0]
    assert beta.score > 0
    fee_note = [c.note for c in beta.criteria if c.criterion == "fee"][0]
    assert "not considered" in fee_note


def test_ranking_weights_tunable():
    c = [
        _cand(dict(doctor_id="x", full_name="X", years_experience=30, open_slots_next_7d=0,
                   hospital_city="Peshawar", hospital_area=None,
                   consultation_fee=None, avg_rating=None, rating_count=0)),
        _cand(dict(doctor_id="y", full_name="Y", years_experience=1, open_slots_next_7d=20,
                   hospital_city="Peshawar", hospital_area=None,
                   consultation_fee=None, avg_rating=None, rating_count=0)),
    ]
    r1 = rank_doctors(c)
    r2 = rank_doctors(c, weights={"experience": 0.9, "availability": 0.05})
    assert r1[0].candidate.full_name != r2[0].candidate.full_name  # weights change the order


def _cand(d: dict):
    from app.services.ranking import DoctorCandidate
    return DoctorCandidate(**d)


def test_detect_emergency_recall_over_precision():
    """docs/05 §2.3: red-flag scan recalls emergencies; false alarms acceptable."""
    flagged, reasons = detect_emergency("Chest pain and shortness of breath")
    assert flagged is True and "breathing difficulty" in reasons

    flagged2, reasons2 = detect_emergency("I have a slight headache")
    assert flagged2 is False

    flagged3, reasons3 = detect_emergency("Heavy uncontrolled bleeding after an accident")
    assert flagged3 is True and "major trauma" in reasons3


def test_mock_provider_emergency_banner():
    provider = MockSymptomProvider()
    result = provider.analyze("Crushing chest pain since morning", emergency_hits=["chest pain"])
    assert result.emergency_flag is True
    assert result.mode == "mock"
    assert "emergency" in result.rationale.lower() or "urgent" in result.rationale.lower()


def test_symptoms_analyze_endpoint(client):
    admin = _register(client, "admin-sx@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="Symptoms Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post("/api/v1/auth/register", json={"email": "staff-sx@example.com", "password": "strong-pass-123", "full_name": "SX", "role": "hospital_staff"})
    _link_staff_to_hospital("staff-sx@example.com", hospital["id"])
    staff = _login(client, "staff-sx@example.com")
    spec = client.post("/api/v1/specialties", json={"name": "Dermatology"}, headers=admin).json()
    client.post("/api/v1/auth/register", json={"email": "dr-skin@example.test", "password": "p1234567", "full_name": "Dr. Skin", "specialty_ids": [spec["id"]], "primary_specialty_id": spec["id"]}, headers=staff)
    r = client.post("/api/v1/doctors", json={"email": "dr-skin@example.test", "password": "p1234567", "full_name": "Dr. Skin", "specialty_ids": [spec["id"]], "primary_specialty_id": spec["id"]}, headers=staff)
    doctor = r.json()
    if "id" in doctor:
        _mark_doctor_verified(doctor["id"])
        client.patch(f"/api/v1/doctors/{doctor['id']}/status", json={"approval_status": "approved"}, headers=admin)

    patient = _register(client, "patient-sx@example.com", ROLE_PATIENT)
    r = client.post(
        "/api/v1/symptoms/analyze",
        params={"text": "Itchy rash on my arms for three days"},
        headers=patient,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["emergency_flag"] is False
    assert body["mode"] == "mock"
    assert body["primary_specialty"] == "Dermatology"  # validated against real DB specialty
    assert body["guidance"]
    assert "Dermatology" in body["rationale"]

    # log persisted
    from app.models.scheduling import SymptomsAnalysisLog
    from tests.conftest import TestSession
    from sqlalchemy import select
    session = TestSession()
    logs = list(session.scalars(select(SymptomsAnalysisLog)))
    session.close()
    assert len(logs) == 1
    assert logs[0].mode == "mock"
    assert logs[0].is_emergency_flag is False


def test_symptoms_emergency_path(client):
    patient = _register(client, "patient-em@example.com", ROLE_PATIENT)
    r = client.post(
        "/api/v1/symptoms/analyze",
        params={"text": "Severe chest pain and cannot breathe"},
        headers=patient,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["emergency_flag"] is True
    assert "emergency" in body["rationale"].lower()
    # Emergency stops routine booking: no doctors suggested
    assert body["suggested_doctors"] == []


def test_unverified_doctor_excluded_from_symptom_suggestions(client):
    """Fix B: _suggest_doctors must exclude unverified doctors even if approval_status='approved'."""
    from datetime import date, time, timedelta
    import uuid as _uuid
    from app.models.doctor import Doctor
    from app.models.scheduling import TimeSlot
    from tests.conftest import TestSession

    admin = _register(client, "admin-ent@example.com", ROLE_SUPER_ADMIN)
    hospital = _create_hospital(client, admin, name="ENT Hospital — synthetic")
    client.patch(f"/api/v1/hospitals/{hospital['id']}/status", json={"approval_status": "approved"}, headers=admin)

    client.post(
        "/api/v1/auth/register",
        json={"email": "staff-ent@example.com", "password": "strong-pass-123", "full_name": "Staff ENT", "role": "hospital_staff"},
    )
    _link_staff_to_hospital("staff-ent@example.com", hospital["id"])
    staff = _login(client, "staff-ent@example.com")
    ent = client.post("/api/v1/specialties", json={"name": "ENT"}, headers=admin).json()

    dr_ver = client.post(
        "/api/v1/doctors",
        json={
            "email": "dr.ent.ver@example.test", "password": "p1234567",
            "full_name": "Dr. ENT Verified", "specialty_ids": [ent["id"]], "primary_specialty_id": ent["id"],
        },
        headers=staff,
    ).json()
    dr_unv = client.post(
        "/api/v1/doctors",
        json={
            "email": "dr.ent.unv@example.test", "password": "p1234567",
            "full_name": "Dr. ENT Unverified", "specialty_ids": [ent["id"]], "primary_specialty_id": ent["id"],
        },
        headers=staff,
    ).json()

    session = TestSession()
    tomorrow = date.today() + timedelta(days=1)
    for doc_id, verified in ((dr_ver["id"], True), (dr_unv["id"], False)):
        doc = session.get(Doctor, _uuid.UUID(doc_id))
        doc.approval_status = "approved"
        doc.is_verified = verified
        session.add(
            TimeSlot(
                doctor_id=doc.id,
                hospital_id=_uuid.UUID(hospital["id"]),
                slot_date=tomorrow,
                start_time=time(9, 0),
                end_time=time(9, 30),
                status="available",
            )
        )
    session.commit()
    session.close()

    patient = _register(client, "patient-ent@example.com", ROLE_PATIENT)
    res = client.post("/api/v1/symptoms/analyze", params={"text": "I have severe ear pain"}, headers=patient)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["primary_specialty"] == "ENT"
    names = [d["full_name"] for d in body["suggested_doctors"]]
    assert "Dr. ENT Verified" in names
    assert "Dr. ENT Unverified" not in names


def test_keyword_specialty_map_uses_canonical_routing_catalogue():
    """Task 4: Every KEYWORD_SPECIALTY_MAP output must exist in ROUTING_SPECIALTIES (and never directory_only)."""
    from app.services.symptoms import DIRECTORY_ONLY_SPECIALTIES, KEYWORD_SPECIALTY_MAP, ROUTING_SPECIALTIES

    for _keywords, specialty in KEYWORD_SPECIALTIES_LOOP() if False else KEYWORD_SPECIALTY_MAP:
        assert specialty in ROUTING_SPECIALTIES, f"{specialty} missing from ROUTING_SPECIALTIES"
        assert specialty not in DIRECTORY_ONLY_SPECIALTIES, f"{specialty} must not be directory_only"


def test_fever_headache_body_pain_weakness_is_general_medicine():
    from app.services.symptoms import MockSymptomProvider, detect_emergency
    text = "I have had a fever for three days, along with headache, body pain, and weakness."
    flagged, hits = detect_emergency(text)
    assert flagged is False
    result = MockSymptomProvider().analyze(text, emergency_hits=hits)
    assert result.primary_specialty == "General Medicine"


def test_one_sided_weakness_speech_difficulty_is_emergency():
    from app.services.symptoms import detect_emergency
    flagged, hits = detect_emergency("sudden one-sided weakness and speech difficulty")
    assert flagged is True
    assert "possible stroke signs" in hits


def test_child_fever_cough_is_pediatrics():
    from app.services.symptoms import MockSymptomProvider
    text = "My five-year-old child has had a fever and cough for two days and is not eating properly."
    result = MockSymptomProvider().analyze(text, emergency_hits=[])
    assert result.primary_specialty == "Pediatrics"


def test_child_cases_route_to_pediatrics():
    from app.services.symptoms import MockSymptomProvider, detect_emergency
    provider = MockSymptomProvider()
    for text in [
        "My 8-year-old child has stomach pain",
        "My 3-year-old toddler has a skin rash",
        "My 10-year-old kid has ear pain",
    ]:
        assert provider.analyze(text, emergency_hits=[]).primary_specialty == "Pediatrics", text
    flagged, hits = detect_emergency("My child has severe difficulty breathing")
    assert flagged is True


def test_twenty_example_cases():
    from app.services.symptoms import MockSymptomProvider, detect_emergency
    cases = [
        ("General Medicine", "I have had a fever for three days, along with headache, body pain, and weakness."),
        ("General Medicine", "I have a runny nose, sneezing, mild fever, sore throat, and body aches."),
        ("Gastroenterology", "I experience stomach pain after eating meals. I also feel nauseous and sometimes vomit."),
        ("Gastroenterology", "I have been experiencing bloating, constipation, and difficulty passing stool for several days."),
        ("Dermatology", "I have red, itchy rashes on both arms and legs. The itching becomes worse at night."),
        ("Dermatology", "I have persistent acne and painful pimples on my face, especially around my cheeks and forehead."),
        ("Cardiology", "My heart sometimes beats very fast, especially when I walk or climb stairs. I also feel tired."),
        ("Cardiology", "I sometimes experience headaches and dizziness. I am also concerned that my blood pressure may be high."),
        ("Ophthalmology", "My eyes are red, itchy, and watery. I also experience blurred vision occasionally."),
        ("Ophthalmology", "I have pain in my right eye, sensitivity to bright light, and difficulty focusing on objects."),
        ("ENT", "I have a sore throat, difficulty swallowing, and pain when drinking water."),
        ("ENT", "I have pain in my left ear, a feeling of blockage, and reduced hearing."),
        ("Orthopedics", "I have lower back pain that becomes worse when sitting for long periods or bending forward."),
        ("Orthopedics", "My right knee hurts when I walk, climb stairs, or stand for a long time."),
        ("Psychiatry", "I have been feeling anxious and stressed for several weeks. I find it difficult to sleep and concentrate."),
        ("Psychiatry", "I have been feeling sad, emotionally exhausted, and uninterested in activities I previously enjoyed."),
        ("Pediatrics", "My five-year-old child has had a fever and cough for two days and is not eating properly."),
        ("Gynecology", "I have irregular menstrual periods and lower abdominal pain."),
        ("EMERGENCY", "I have severe chest pain, difficulty breathing, and feel like I might faint."),
        ("EMERGENCY", "My face suddenly feels weak on one side, and I am having difficulty speaking clearly."),
    ]
    provider = MockSymptomProvider()
    for expected, text in cases:
        flagged, hits = detect_emergency(text)
        got = "EMERGENCY" if flagged else provider.analyze(text, emergency_hits=hits).primary_specialty
        assert got == expected, f"{text!r}: expected {expected}, got {got}"
