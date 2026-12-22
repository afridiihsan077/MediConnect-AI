# 06 — Research and Literature Review

**Project:** MediConnect AI — AI-Powered Smart Doctor Recommendation & Automated Hospital Appointment Booking System for Pakistan (Peshawar pilot)
**Document type:** Research questions and literature review (working draft)
**Status:** Planning draft — to be expanded after full research

> **Citation policy:** this draft cites only well-known, verifiable works that the author is certain exist. Research themes are otherwise described generically. No statistics, findings, or citations are fabricated. The reference list will be verified and expanded during the full literature study.

---

## 1. Research Questions

**RQ1.** How can free-text symptom descriptions from patients be reliably mapped to an appropriate medical **specialty** (not a diagnosis) by an LLM, with structured validation, confidence handling, and reliable emergency detection?

**RQ2.** How can doctors be ranked for a patient in a way that is **transparent and explainable**, using multi-criteria data (qualifications, availability, location, fee, verified feedback), while handling **missing data fairly** in a sparse-data setting such as an early deployment?

**RQ3.** How can Retrieval-Augmented Generation (RAG) ground a health-information assistant in a curated knowledge base so that answers are **faithful to sources and correctly cited**?

**RQ4.** How can LLM-driven workflows be **controlled and bounded** (via graph-based agent orchestration with guarded tool calls) so that safety, auditability, and termination are guaranteed in a medical-adjacent application?

**RQ5.** How can transactional appointment booking be protected against **concurrency defects** (double-booking under simultaneous requests) in a web application backed by a relational database?

**RQ6.** How can an AI-assisted healthcare system remain fully functional and testable without paid AI services (Mock Mode), and does that mode preserve identical safety behavior?

---

## 2. Review of Existing Systems and Appointment Platforms

*Described generically by category. No specific vendor is evaluated with invented data; where real platforms are discussed in the final thesis, claims will be based on their actual public documentation.*

### 2.1 Generic appointment-booking portals

Consumer-facing platforms that list doctors across specialties and let patients filter by city, fee, and availability, and request bookings.

- **Typical strengths:** large doctor directories; familiar filter-based search; simple booking request flows.
- **Observed gaps relevant to this project:** ranking/display order is frequently opaque to the patient; patients must already know which specialty they need; feedback systems may mix verified and unverified reviews; limited structured symptom guidance before the search step.

### 2.2 Telehealth and symptom-checker platforms

Platforms offering online consultations or interactive symptom questionnaires.

- **Typical strengths:** accessible first contact point; structured symptom intake; triage outputs that direct users to a care level.
- **Observed gaps relevant to this project:** symptom checkers commonly target triage/condition likelihood rather than **specialty routing into a real booking flow**; free-text understanding is often rigid (fixed question trees); explanation of *why* a suggestion was made is limited; some tools drift toward condition-level suggestions, which MediConnect AI deliberately avoids.

### 2.3 Hospital information management systems (HMS)

Software used inside hospitals to manage registration, scheduling, billing, and records.

- **Typical strengths:** mature scheduling inside a single institution; role-based workflows for staff.
- **Observed gaps relevant to this project:** typically institution-centric rather than patient-centric across hospitals; little or no AI assistance for choosing the right specialty/doctor; rarely expose transparent ranking or knowledge-grounded patient guidance; inter-hospital discovery is not the focus.

### 2.4 Synthesis

No single category combines: (a) free-text symptom-to-specialty routing, (b) explainable multi-criteria doctor ranking with fair missing-data handling, (c) transactional multi-hospital booking with concurrency control, and (d) safety-first AI guardrails with a citation-based knowledge assistant. That combination is the space MediConnect AI targets.

---

## 3. Research Themes

### 3a. Symptom checkers and triage systems

Research in this area studies how digital tools collect symptoms and steer users to an appropriate level or type of care. Recurring concerns in the literature and practice include: safe behavior under urgent presentations (high sensitivity to red flags), avoidance of overconfident condition-level outputs, and the difficulty of evaluating such tools against clinical ground truth. MediConnect AI adopts the safety posture of this field — urgency detection with recall prioritized, and a strict "routing not diagnosing" boundary — while reducing the rigidity of question-tree intake by allowing free text interpreted by an LLM with structured validation.

### 3b. Recommender systems in healthcare

Healthcare recommendation differs from classic e-commerce recommendation: the item space (doctors) is small and structured, cold-start is common (new doctors with no feedback), and explanations are ethically important. Multi-criteria decision analysis and weighted scoring are long-established, interpretable approaches that suit this setting better than opaque learned rankers for an FYP-scale, auditable system. The missing-data re-normalization approach in doc 05 is a direct design response to cold-start/sparsity: absent attributes are excluded and remaining weights re-normalized, rather than imputed as zeros.

### 3c. Large language models and prompt engineering

The Transformer architecture (Vaswani et al., 2017) underlies modern LLMs, and BERT (Devlin et al., 2019) demonstrated the effectiveness of large-scale pre-trained language representations for classification-style tasks. Contemporary instruction-tuned LLMs can perform the interpretive step MediConnect AI needs (mapping symptoms to a specialty from a closed list) when given precise prompts, closed output schemas, and external validation. The project's prompt-engineering approach: fixed system prompts, closed enumerations, JSON-structured outputs enforced by Pydantic, bounded retries, and deterministic fallback — treating the LLM as an unreliable-but-useful component behind hard validation.

### 3d. Retrieval-Augmented Generation for medical knowledge

RAG (Lewis et al., 2020) combines a retriever over a document corpus with a generator conditioned on retrieved passages, reducing hallucination and enabling source attribution — properties that matter in the medical domain. MediConnect AI applies RAG narrowly: a curated, provenance-tracked knowledge base, pgvector similarity search, answers restricted to retrieved context, and mandatory citation rendering with programmatic citation-correctness checks.

### 3e. Agentic workflows

ReAct (Yao et al., 2022) interleaves reasoning traces with tool actions and is the foundational pattern for LLM agents that call tools. Follow-on work and frameworks (including graph-based orchestration such as LangGraph) emphasize explicit control flow, state machines, and bounded loops over free-running autonomy. MediConnect AI's agent is deliberately conservative: a fixed LangGraph state machine, a whitelist of read-only, typed tools, hard iteration limits, and explicit refusal/failure nodes — applying the agentic pattern where it helps (multi-step interpretation and retrieval) without surrendering control.

### 3f. Transparency and explainability in recommendations

Explainable recommendation research argues that users can better assess and trust recommendations when the system shows the factors behind them. In this project explainability is implemented deterministically: per-criterion score contributions and weight transparency for every ranked doctor, plus explicit statements about excluded (missing) criteria. This is a design commitment rather than a post-hoc explanation layer, which keeps the explanations verifiable against the actual scoring code.

---

## 4. Identified Research Gap

Within the reviewed categories and themes, the following combination appears unaddressed for the Pakistani context:

1. **Routing, not diagnosing:** most accessible tools either stop at triage or push toward condition guesses; a specialty-routing step embedded directly into a real booking pipeline is uncommon.
2. **Explainable ranking with fair missing-data handling** in sparse, early-stage doctor datasets (typical for a city-level pilot where many doctors lack fees/reviews).
3. **Safety-first LLM integration with guaranteed-bounded workflows** (structured outputs, guarded read-only tools, refusal paths, bounded loops) as a first-class design constraint rather than an afterthought.
4. **Operational independence from paid AI services** (Mock Mode with identical safety behavior) — rarely offered by AI health tools, but essential for an FYP budget, offline demos, and deterministic testing.
5. **Local fit:** multi-hospital discovery at city level (Peshawar) with hospital data isolation and role-based access for hospital staff — a middle ground between consumer portals and single-institution HMS products.

---

## 5. Implications for Design

| Finding/theme | Design decision in MediConnect AI |
|---|---|
| Triage safety concerns (3a) | Two-layer emergency detection; recall prioritized; no-diagnosis rule; disclaimers everywhere |
| Cold-start/sparsity in recommenders (3b) | Weight re-normalization over available criteria; missing data never penalizes; verified-feedback-only scoring |
| LLM unreliability (3c) | Pydantic-validated structured outputs; bounded retries; deterministic rule fallback (Mock Mode) |
| Hallucination risk in medical Q&A (3d) | Curated KB, provenance table, context-restricted answering, mandatory resolvable citations |
| Agent control-flow risks (3e) | LangGraph fixed state machine; whitelisted read-only tools; hard loop bounds; explicit refusal nodes |
| Explainability expectations (3f) | Per-criterion contribution display; weight transparency; audit logging of AI decisions |
| Concurrency risk in booking (RQ5) | Transactional booking engine with database-level concurrency control (covered in docs 03/04) |

---

## 6. References (verified core list)

1. Vaswani, A., Shazeer, N., Parmar, N., Uszkoreit, J., Jones, L., Gomez, A. N., Kaiser, Ł., & Polosukhin, I. (2017). *Attention Is All You Need.* Advances in Neural Information Processing Systems (NeurIPS) 30.
2. Devlin, J., Chang, M.-W., Lee, K., & Toutanova, K. (2019). *BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding.* Proceedings of NAACL-HLT.
3. Lewis, P., Perez, E., Piktus, A., et al. (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.* Advances in Neural Information Processing Systems (NeurIPS) 33.
4. Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2022). *ReAct: Synergizing Reasoning and Acting in Language Models.* arXiv:2210.03629 / ICLR 2023.

> **Note:** This is a minimal verified-core list. The final literature review will add: healthcare recommender-system literature, symptom-checker evaluation studies, explainable recommendation work, RAG evaluation methods, agentic-workflow literature, and multi-criteria decision analysis references — each to be verified for existence and correct bibliographic details before inclusion. No citation will be included unless its existence and content are confirmed.
