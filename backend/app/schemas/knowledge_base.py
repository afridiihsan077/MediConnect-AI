"""Pydantic schemas for knowledge base, RAG answers, and notifications."""
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field


def _to_str(value):
    return str(value) if isinstance(value, uuid.UUID) else value


Str = Annotated[str, BeforeValidator(_to_str)]


# ---------- KB Document ----------
class KBDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    source_label: str = Field(min_length=1, max_length=200)
    hospital_id: str | None = None  # str so platform-wide docs can omit it


class KBDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Str
    title: str
    content: str
    source_label: str
    status: str
    hospital_id: Str | None = None
    created_by: Str | None = None
    created_at: datetime


class KBStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|retired)$")


# ---------- KB Chunk ----------
class KBChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chunk_text: str
    chunk_index: int


# ---------- RAG answer ----------
class RAGAsk(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    hospital_id: str | None = None


class RAGAnswer(BaseModel):
    answer: str
    citations: list[dict] = Field(default_factory=list)
    scope_guard: str


# ---------- Notifications ----------
class SendEmail(BaseModel):
    to: EmailStr
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class RemindAppointment(BaseModel):
    appointment_id: str
    patient_email: EmailStr
    when_iso: str
