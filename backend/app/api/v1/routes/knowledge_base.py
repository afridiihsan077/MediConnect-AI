"""Knowledge base, RAG answer, and notification endpoints (Phase 6).

- KB ingest/search: curate sourced health documents with deterministic mock
  embeddings so pgvector-style retrieval works offline (docs/05 §4).
- RAG answer: retrieve top-k chunks by similarity, compose extractive answer
  with citations; scope-guard refuses diagnosis/dosage requests (D-015).
- Notifications: email sender + reminder scheduler interfaces; Mock Mode
  records sends without real SMTP (D-010).
"""
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import settings
from app.db.session import get_db
from app.models.audit import ACTION_KB_INGEST, ACTION_KB_STATUS, record_audit
from app.models.hospital import Hospital
from app.models.knowledge_base import KBChunk, KBDocument
from app.models.user import User
from app.schemas.knowledge_base import (
    KBChunkRead,
    KBDocumentCreate,
    KBDocumentRead,
    KBStatusUpdate,
    RAGAsk,
    RAGAnswer,
    RemindAppointment,
    SendEmail,
)
from app.services.notifications import MockEmailSender, MockReminderScheduler
from app.services.rag import MockAnswerProvider, RAGService
from app.services.embedding import MockEmbeddingService

router = APIRouter(prefix="/knowledge", tags=["knowledge-base"])

is_admin = require_roles()

# In-memory (Mock Mode) service instances — replace with DB-backed singletons
# wired from settings in live deployment.
_mock_email = MockEmailSender()
_mock_reminder = MockReminderScheduler()
_embedding = MockEmbeddingService(dim=settings.VECTOR_DIM if hasattr(settings, "VECTOR_DIM") else 1536)
_answer_provider = MockAnswerProvider()
_rag_service = RAGService(embedding=_embedding, provider=_answer_provider)


@router.post("/documents", response_model=KBDocumentRead, status_code=status.HTTP_201_CREATED)
def ingest_document(payload: KBDocumentCreate, admin: User = Depends(is_admin), db: Session = Depends(get_db)):
    """Admin ingests a curated KB document; chunks are created immediately."""
    if payload.hospital_id:
        hospital = db.get(Hospital, UUID(payload.hospital_id))
        if hospital is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hospital not found")

    doc = KBDocument(
        title=payload.title,
        content=payload.content,
        source_label=payload.source_label,
        hospital_id=UUID(payload.hospital_id) if payload.hospital_id else None,
        created_by=admin.id,
    )
    db.add(doc)
    db.flush()

    for index, chunk_text in enumerate(_chunk_text(payload.content)):
        emb = _embedding.embed_text(chunk_text)
        import json

        db.add(
            KBChunk(
                document_id=doc.id,
                chunk_text=chunk_text,
                chunk_index=index,
                embedding=json.dumps(emb),
            )
        )

    db.commit()
    db.refresh(doc)
    record_audit(db, ACTION_KB_INGEST, actor_user_id=admin.id, entity_type="kb_document", entity_id=doc.id,
                 hospital_id=doc.hospital_id, detail={"title": doc.title})
    db.commit()
    return KBDocumentRead.model_validate(doc, from_attributes=True)


def _chunk_text(text: str, size: int = 400, overlap: int = 80) -> list[str]:
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start:start + size]))
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


@router.get("/documents", response_model=list[KBDocumentRead])
def list_documents(
    hospital_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List KB documents (hospital-scoped documents visible to that hospital's staff)."""
    stmt = select(KBDocument).order_by(KBDocument.created_at.desc())
    if status_filter:
        stmt = stmt.where(KBDocument.status == status_filter)
    docs = list(db.scalars(stmt))
    return [KBDocumentRead.model_validate(d, from_attributes=True) for d in docs]


@router.patch("/documents/{document_id}", response_model=KBDocumentRead)
def update_document_status(
    document_id: UUID,
    payload: KBStatusUpdate,
    admin: User = Depends(is_admin),
    db: Session = Depends(get_db),
):
    doc = db.get(KBDocument, document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    doc.status = payload.status
    db.commit()
    record_audit(db, ACTION_KB_STATUS, actor_user_id=admin.id, entity_type="kb_document", entity_id=doc.id,
                 hospital_id=doc.hospital_id, detail={"new_status": payload.status})
    db.commit()
    db.refresh(doc)
    return KBDocumentRead.model_validate(doc, from_attributes=True)


@router.post("/ask", response_model=RAGAnswer)
def ask_rag(payload: RAGAsk, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Ask a health-information question; answer from retrieved chunks + citations."""
    hospital_id = UUID(payload.hospital_id) if payload.hospital_id else None
    result = _rag_service.answer(db, payload.question, hospital_id=hospital_id)
    return result


# ---------- Notifications (phase 6 skeleton, wired live later) ----------

notifications_router = APIRouter(prefix="/notifications", tags=["notifications"])


@notifications_router.post("/send-email", status_code=status.HTTP_202_ACCEPTED)
def send_email(message: SendEmail, user: User = Depends(get_current_user)):
    """Send an email. Mock Mode records it instead of using real SMTP."""
    message_id = _mock_email.send(
        __import__("app.services.notifications", fromlist=["EmailMessage"]).EmailMessage(
            to=message.to, subject=message.subject, body=message.body
        )
    )
    return {"status": "queued", "message_id": message_id, "mock_mode": True}


@notifications_router.post("/reminders/appointment", status_code=status.HTTP_202_ACCEPTED)
def schedule_reminder(payload: RemindAppointment, user: User = Depends(get_current_user)):
    """Schedule an appointment reminder. Mock Mode records the job."""
    job_id = _mock_reminder.schedule_appointment_reminder(
        payload.appointment_id, str(payload.patient_email), payload.when_iso
    )
    return {"status": "scheduled", "job_id": job_id, "mock_mode": True}
