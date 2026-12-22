"""RAG retrieval + answer composition with citations (docs/05 §4).

Retrieval is similarity search over KB chunks using the embedding service.
Answers are composed strictly from retrieved context with source citations.
Out-of-scope requests (diagnosis, dosage) are refused and redirected.
"""
from abc import ABC, abstractmethod
from collections import defaultdict
from math import sqrt

from app.models.knowledge_base import KBChunk, KBDocument
from app.services.embedding import EmbeddingService


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sqrt(sum(x * x for x in a)) or 1.0
    nb = sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


def _chunk_text(text: str, size: int = 400, overlap: int = 80) -> list[str]:
    """Split text into overlapping chunks (~300-500 tokens target)."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        chunk = " ".join(words[start:start + size])
        chunks.append(chunk)
        if start + size >= len(words):
            break
        start += size - overlap
    return chunks


class AnswerProvider(ABC):
    """Mode-agnostic answer composition contract."""
    @abstractmethod
    def compose_answer(self, question: str, contexts: list[tuple[str, str]]) -> str: ...


class MockAnswerProvider(AnswerProvider):
    """Extractive, non-LLM summarizer for Mock Mode (docs/05 §8.2).

    Returns the most relevant sentence(s) from retrieved contexts with citations.
    Never hallucinates beyond retrieved text.
    """

    def compose_answer(self, question: str, contexts: list[tuple[str, str]]) -> str:
        if not contexts:
            return "No relevant information was found in the knowledge base for your question."
        qwords = set(question.lower().split())
        best_sentences: list[str] = []
        seen = set()
        for text, _label in contexts:
            for sentence in _split_sentences(text):
                skey = sentence.strip().lower()
                if skey in seen:
                    continue
                score = sum(1 for w in qwords if w in skey)
                if score > 0 and sentence.strip() not in seen:
                    best_sentences.append(sentence.strip())
                    seen.add(sentence.strip())
        if not best_sentences:
            best_sentences = [contexts[0][0][:200] + "…"]
        return " ".join(best_sentences[:3])


def _split_sentences(text: str) -> list[str]:
    import re
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


class RAGService:
    """Retrieve top-k chunks and compose an answer with citations."""

    def __init__(self, embedding: EmbeddingService, provider: AnswerProvider, min_similarity: float = 0.15, top_k: int = 5):
        self.embedding = embedding
        self.provider = provider
        self.min_similarity = min_similarity
        self.top_k = top_k

    def retrieve(self, db, question: str, hospital_id=None, docs_only=None) -> list[dict]:
        """Return top-k chunks with document metadata, scoped by hospital isolation."""
        qvec = self.embedding.embed_text(question)
        stmt = select_chunks(db, hospital_id=hospital_id)
        scored = []
        for row in stmt:
            chunk_text = row[0]
            label = row[1]
            doc_title = row[2]
            emb_json = row[3]
            if not emb_json:
                continue
            try:
                import json
                cvec = [float(x) for x in json.loads(emb_json)]
            except Exception:
                continue
            sim = _cosine(qvec, cvec)
            if sim >= self.min_similarity:
                scored.append((sim, chunk_text, label, doc_title))
        scored.sort(key=lambda x: -x[0])
        return [
            {"similarity": round(sim, 4), "chunk_text": ct, "source_label": lab, "document_title": dt}
            for sim, ct, lab, dt in scored[: self.top_k]
        ]

    def answer(self, db, question: str, hospital_id=None) -> dict:
        """Retrieve + compose answer; scope-guard refuses out-of-scope requests."""
        if _is_out_of_scope(question):
            return {
                "answer": (
                    "I can't help with that request. I only provide general health information "
                    "from curated sources — not diagnoses, medication doses, or treatment advice. "
                    "For personal symptoms, use the symptom-analysis tool or consult a qualified doctor."
                ),
                "citations": [],
                "scope_guard": "refused",
            }

        chunks = self.retrieve(db, question, hospital_id=hospital_id)
        contexts = [(c["chunk_text"], c["source_label"]) for c in chunks]
        answer_text = self.provider.compose_answer(question, contexts)

        citations = [
            {"source_label": c["source_label"], "document_title": c["document_title"], "similarity": c["similarity"]}
            for c in chunks
        ]
        return {"answer": answer_text, "citations": citations, "scope_guard": "ok"}


def _is_out_of_scope(question: str) -> bool:
    flags = [
        "dosage", "mg ", "tablet", "prescribe", "medicine for", "cure my",
        "do i have", "am i pregnant", "diagnose", "what disease", "which drug",
        "take this drug", "how many pills",
    ]
    q = question.lower()
    return any(f in q for f in flags)


def select_chunks(db, hospital_id=None):
    from sqlalchemy import select

    stmt = select(KBChunk.chunk_text, KBDocument.source_label, KBDocument.title, KBChunk.embedding).join(
        KBDocument, KBDocument.id == KBChunk.document_id
    ).where(KBDocument.status == "active")
    if hospital_id is not None:
        stmt = stmt.where((KBDocument.hospital_id == hospital_id) | (KBDocument.hospital_id.is_(None)))
    return db.execute(stmt).fetchall()
