# 05 — AI and ML Design

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System for Pakistan (Peshawar pilot)
**Document type:** AI/ML subsystem design
**Status:** Planning draft

---

## 1. AI System Overview

MediConnect AI uses AI in three narrowly-scoped roles, all of which are assistive rather than diagnostic:

1. **Symptom understanding** — interpret a patient's free-text symptom description and suggest the most relevant medical specialty (and urgency flag) so the patient can be matched with suitable doctors.
2. **Transparent doctor ranking** — score and order candidate doctors using an explainable multi-criteria algorithm. The ranking itself is deterministic backend logic, not an opaque model.
3. **Knowledge-grounded assistance** — answer general, non-diagnostic health-information questions using a Retrieval-Augmented Generation (RAG) knowledge base with visible citations.

Supporting infrastructure:

| Component | Technology | Role |
|---|---|---|
| LLM access layer | LangChain wrappers around a configurable LLM provider | Prompting, structured output parsing |
| Agent orchestration | LangGraph | Controlled, deterministic multi-step workflow graph |
| Structured validation | Pydantic | Every LLM output is parsed and validated before use |
| Vector store | PostgreSQL + pgvector | Embedding storage and similarity search |
| Caching / jobs | Redis | Response caching, notification scheduling |
| Fallback | Mock Mode | Deterministic keyword/rule engine when no LLM is configured |

**Core design rule:** the LLM *interprets*; the backend *validates and decides*. No LLM output reaches the patient or the database without passing through a Pydantic schema and explicit backend checks.

---

## 2. Symptom-to-Specialty Classification Design

### 2.1 Objective

Map a patient's free-text symptom description to:

- one primary medical specialty (from a fixed, closed list, e.g. Cardiology, Dermatology, ENT, General Medicine, Gastroenterology, Orthopedics, Psychiatry, Pediatrics, Gynecology, etc.),
- a confidence indicator,
- an emergency/urgency flag with a recommended action,
- a short plain-language rationale the patient can read.

### 2.2 LLM-based pipeline

1. **Input capture** — patient submits free text plus optional structured fields (age band, duration, severity self-rating). Inputs are length-limited and sanitized.
2. **Prompting** — a fixed system prompt defines the task, the closed specialty list, the "never diagnose" rule, and the emergency-detection duty. The prompt instructs the model to output JSON.
3. **Structured output** — the response is parsed into a Pydantic model:

   ```json
   {
     "primary_specialty": "Dermatology",
     "alternate_specialty": "General Medicine",
     "confidence": "high | medium | low",
     "emergency_flag": false,
     "emergency_reason": null,
     "red_flag_symptoms": [],
     "rationale": "Skin rash with itching localized to the arms...",
     "followup_questions": ["How long has the rash been present?"]
   }
   ```
4. **Backend validation** — the specialty must exist in the configured specialty table; confidence below a threshold, or implausible/incoherent output, downgrades the result to "browse all specialties" with a suggested shortlist instead of a single pick.
5. **Presentation** — the patient sees the suggested specialty, the rationale, and an explicit disclaimer. The patient always retains the option to choose any specialty manually.

### 2.3 Emergency detection

A two-layer mechanism:

- **Layer 1 (deterministic):** a curated list of red-flag phrases (e.g. chest pain with breathlessness, heavy uncontrolled bleeding, stroke-type facial droop/slurred speech, suicidal intent, convulsions, unconsciousness) triggers an emergency banner immediately, before any LLM call.
- **Layer 2 (LLM):** the LLM is also instructed to flag emergencies; any LLM emergency flag OR a Layer 1 hit results in the emergency path: prominent advice to seek immediate/emergency care, display of emergency contact guidance, and booking is de-emphasized (still allowed for follow-up, but never presented as the solution to an emergency).

Emergency detection is tuned for **recall over precision** — false alarms are acceptable; missed emergencies are not.

### 2.4 Mock Mode fallback

When no paid LLM is configured (development, demo, cost-limited periods):

- A deterministic keyword/rule engine scans the text against a symptom–specialty keyword map (e.g. "rash, itching, acne → Dermatology"; "fever, cough, flu → General Medicine").
- Emergency keywords use the same Layer 1 red-flag list, so safety behavior is identical in Mock Mode.
- Output conforms to the exact same Pydantic schema, confidence is labeled "mock", and the UI displays a "simplified mode" notice.
- This keeps the entire system testable and demonstrable without any external API dependency or cost.

---

## 3. Doctor Ranking Algorithm

### 3.1 Criteria and weights

Ranking is a weighted multi-criteria score computed in the backend over doctors whose specialty matches the request (or whose hospital/area matches a direct search):

| Criterion | Example weight | Source of data |
|---|---|---|
| Specialty match | fixed filter (gate) | doctor profile |
| Qualifications | w1 | verified qualifications (degrees, PMDC registration) |
| Availability | w2 | schedules with open slots in the requested window |
| Location proximity | w3 | hospital/area vs patient-selected city/area |
| Consultation fee | w4 | published fee (lower relative fee scores better) |
| Patient feedback | w5 | verified post-appointment ratings only |

Weights are stored in configuration (not hard-coded), so they can be tuned during evaluation. Illustrative starting weights are defined at implementation time and validated against the evaluation rubric in doc 08.

### 3.2 Explainability (mandatory)

For every ranked list, the system produces a per-doctor explanation object:

- the criteria and weights used,
- the doctor's contribution per criterion (e.g. "Availability: 3 slots this week — strong"),
- a one-sentence human-readable summary ("Ranked 1st mainly because of open slots this week and high verified feedback; fee is above average for this specialty").

The UI renders this alongside the list — the patient can always see **why** each doctor is positioned where they are.

### 3.3 Missing-data handling

- Missing data is **never treated as a negative signal**. A doctor with no recorded fee, no feedback yet, or an incomplete profile is not penalized below comparable doctors who have data.
- Implementation: each criterion score is computed only over doctors that have that datum; when data is absent, the criterion is excluded from that doctor's weighted sum and the remaining weights are re-normalized. The explanation explicitly states "fee not yet published — not considered in this ranking".
- Newly registered doctors therefore start on a level playing field, and the ranking degrades gracefully in a sparse-data environment (expected in the Peshawar pilot).

### 3.4 Fairness and integrity constraints

- Only **verified, staff-entered** data feeds the ranking. There are no fabricated reviews, fees, or qualifications anywhere in the system.
- Feedback scores use only ratings from completed appointments (verified patients).
- The scoring code is pure and deterministic — same inputs always produce the same order, which makes it unit-testable and auditable.

---

## 4. RAG Design (Retrieval-Augmented Generation)

### 4.1 Purpose

Ground general health-information answers in a curated knowledge base, with citations, so the chat assistant never answers from raw model memory alone.

### 4.2 Knowledge base

- Sources: a curated set of freely available, reputable public-health materials (e.g. WHO, CDC, national health ministry guidance) selected at build time and recorded with title, publisher, and URL in a sources table. Only genuinely accessible, verifiable documents are ingested.
- Scope: general wellness, disease-awareness descriptions, prevention guidance, and "when to see a doctor" guidance. The KB deliberately excludes material that encourages self-diagnosis or medication dosing advice.

### 4.3 Ingestion pipeline

1. Fetch/collect document → record provenance metadata (source id, title, publisher, URL, retrieval date).
2. **Chunking** — split into overlapping chunks (target ~300–500 tokens with overlap), keeping headings as section metadata.
3. **Embedding** — each chunk is embedded with a configurable embedding model; vectors stored in `pgvector` alongside chunk text and metadata.
4. Index is rebuilt via a scriptable pipeline; re-ingestion replaces, never duplicates.

### 4.4 Retrieval and answering

1. Patient question is embedded; top-k similar chunks are retrieved via pgvector cosine similarity (k configurable, with a minimum-similarity cutoff).
2. Retrieved chunks plus the question go to the LLM with a strict prompt: answer **only** from the provided context; if the context does not contain the answer, say so.
3. The response schema (Pydantic) requires: answer text, and the list of source chunk ids actually used.
4. The UI displays the answer with **clickable citations** (source title, publisher, section). An answer without resolvable citations is not shown as a sourced answer.

### 4.5 Scope guard

The RAG assistant refuses out-of-scope requests: diagnosis of a specific personal condition, drug dosage recommendations, and comparisons of specific medicines. It redirects those to the symptom-analysis flow (which suggests a specialty) or advises consulting a doctor.

---

## 5. LangGraph Agent Workflow

### 5.1 Why a graph, not free-form

A free-running agent loop is unsuitable for a medical-adjacent system. LangGraph is used to define a **fixed state machine** where every LLM step is bounded, every tool call is validated, and every path terminates.

### 5.2 State

The graph state carries: user utterance, structured symptom analysis result, emergency flag, conversation phase, tool-call ledger, retrieved sources, and the final response envelope.

### 5.3 Nodes and edges (simplified)

```
START
  → emergency_check            (deterministic; Layer 1)
       ├─ emergency detected → EMERGENCY_RESPONSE node → END
       └─ clear → classify_intent
classify_intent
       ├─ symptom_flow  → analyze_symptoms (LLM + Pydantic)
       ├─ info_question → rag_retrieve → compose_answer
       └─ booking/help  → handoff to normal app flows (no LLM needed)
analyze_symptoms
       ├─ valid structured output → suggest_specialties → END
       ├─ invalid/unparsable (after N retries) → MOCK/rule fallback or graceful
       │    "I could not analyze this — please pick a specialty" path → END
       └─ out-of-scope request → REFUSAL node → END
compose_answer
       └─ citation check passes → END; fails → re-retrieve (bounded) or
            honest "insufficient sourced information" path → END
```

### 5.4 Guarded tool calls

- The agent may only call whitelisted tools: `search_doctors`, `check_availability`, `kb_search`. Each tool has a typed Pydantic input schema; malformed arguments are rejected, not executed.
- Tools are **read-only**. No agent tool can create, modify, or delete bookings or any record. Booking happens exclusively through the normal transactional booking API outside the agent.
- Every tool call is logged (who, when, arguments, result summary) for audit.

### 5.5 Refusal paths

Explicit refusal node handles: diagnosis demands ("do I have diabetes?"), medication dosing requests, and requests to bypass safety rules. The refusal is polite, explains the boundary, and offers the supported alternative (specialty suggestion, sourced information, or doctor search).

### 5.6 Loop bounds

Every iterative step (retries on invalid output, re-retrieval rounds) has a hard maximum. On exhaustion the graph routes to a graceful failure path rather than looping or hallucinating.

---

## 6. Safety Guardrails

| Guardrail | Mechanism |
|---|---|
| No diagnosis, ever | Prompt-level rule + output schema contains no diagnosis field + refusal node for diagnosis requests + global disclaimer on all AI output |
| Emergency symptom handling | Deterministic red-flag layer (always on, including Mock Mode) + LLM flag; recall prioritized; emergency banner and care-seeking advice |
| Structured output enforcement | All LLM responses parsed via Pydantic; invalid output rejected and retried within bounds, then falls back |
| Validated tool calls | Whitelisted read-only tools; typed inputs; full audit log |
| Hallucination containment for KB answers | Answer strictly from retrieved context; citation check before display; honest failure message |
| Data privacy | Symptom text stored minimally, tied to consent record; AI interactions audit-logged; no symptom data exposed across hospital boundaries |
| Disclaimers | Fixed disclaimer text on every AI-assisted screen: informational only, not a diagnosis, always consult a qualified doctor |
| Human override | Patient can always ignore AI suggestions and browse/search doctors manually; staff dashboards show raw data, not AI summaries |

---

## 7. Evaluation Metrics

| Area | Metric | Method | Target |
|---|---|---|---|
| Specialty suggestion | Top-1 accuracy on labelled symptom cases | Curated synthetic evaluation set (English + common Roman-Urdu phrasings), each case labelled with the clinically sensible specialty by documented reasoning | 【target %】 |
| Specialty suggestion | Top-3 accuracy | Same set | 【target %】 |
| Emergency detection | Recall on red-flag cases | Red-flag test corpus (must include Mock Mode runs) | 【target %, expected very high】 |
| Emergency detection | False-alarm rate | Non-emergency corpus | documented, acceptable level |
| Ranking relevance | Rubric-based quality check | Given fixed patient scenarios, does the top-ranked set reflect the stated criteria without unexplained anomalies? Reviewed against explanation text | rubric pass |
| Ranking explainability | Explanation completeness | Every ranked result carries per-criterion contributions; audited programmatically | 100% of results |
| RAG faithfulness | Answers supported by retrieved context | Sampled Q&A judged against source chunks | 【target %】 |
| RAG citations | Citation correctness | Every cited source resolves to a real chunk of the real recorded document | 100% on sampled answers |
| Mock Mode parity | Same safety behavior as LLM mode | Emergency corpus run in both modes | identical emergency behavior |

Detailed targets and test procedures are defined in doc 08 (Testing and Evaluation).

---

## 8. Model / Tool Choices and Mock Mode Strategy

### 8.1 Choices and rationale

| Choice | Rationale |
|---|---|
| LangChain for LLM access | Standard abstraction over providers; structured-output parsing utilities; swap providers via configuration |
| LangGraph for orchestration | Explicit state machine with bounded loops and enforced edges — auditable control flow instead of autonomous looping |
| Pydantic everywhere on the LLM boundary | Validation is the safety net; no free-text LLM output is trusted |
| PostgreSQL + pgvector (no separate vector DB) | One database for transactional data and embeddings; simpler deployment for an FYP; hospital data isolation enforced by the same row-level rules |
| Redis | Caching of LLM/embedding results where safe, and background jobs for notifications/reminders |
| Pytest | Unit/integration tests including AI-boundary tests with recorded/mock LLM responses |

### 8.2 Mock Mode strategy

- **Config-driven activation:** `AI_MODE = mock | live` in configuration; no code changes to switch.
- **Identical contracts:** Mock components implement the same interfaces and emit the same Pydantic schemas as live components, so the frontend, tests, and workflows are agnostic to the mode.
- **Scope of mocks:** symptom classification (keyword rules), embedding (deterministic local hashing embedding so pgvector retrieval is still exercised), RAG (retrieval over the real local KB with extractive, non-LLM summarization).
- **What mocks never skip:** emergency detection, validation, audit logging, and citation rendering all run identically in Mock Mode.
- **Purpose:** zero-cost development and demos, offline resilience, deterministic tests, and a clean demonstration that system safety does not depend on a paid API.

---

*Related documents: 03 Database Design, 04 Backend/API Design, 06 Research and Literature Review, 08 Testing and Evaluation.*
