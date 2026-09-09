"""Text embedding service backed by sentence-transformers.

The model is loaded lazily on first use to keep app startup fast and to
avoid heavy downloads when the model endpoint isn't exercised.
"""
import re

from ..config import settings

_model = None


def get_embedder():
        global _model
        if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
        model = get_embedder()
        vectors = model.encode(texts, normalize_embeddings=True)
        return [v.tolist() for v in vectors]


def embed_text(text: str) -> list[float]:
        return embed_texts([text])[0]


# ── Chunking ──────────────────────────────────────────────────────────
def chunk_text(text: str, chunk_size: int | None = None, overlap: int | None = None) -> list[str]:
        """Split text into overlapping chunks preserving word boundaries."""
        size = chunk_size or settings.CHUNK_SIZE
        ov = overlap if overlap is not None else settings.CHUNK_OVERLAP
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= size:
                return [text] if text else []
        chunks: list[str] = []
        start = 0
        step = size - ov
        while start < len(text):
                end = min(start + size, len(text))
                chunk = text[start:end]
                # don't cut words mid-way unless it's the last chunk
                if end < len(text):
                        space = chunk.rfind(" ")
                        if space > size // 2:
                                end = start + space
                                chunk = text[start:end]
                chunks.append(chunk.strip())
                if end >= len(text):
                        break
                start = end - ov
        return [c for c in chunks if c]


# ── PII redaction (per Dev rules §3.2) ────────────────────────────────
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CREDIT_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")


def redact_pii(text: str) -> str:
        """Replace common PII (email, phone, SSN, credit card) with placeholders."""
        text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
        text = _SSN_RE.sub("[REDACTED_SSN]", text)
        text = _CREDIT_RE.sub("[REDACTED_CARD]", text)
        text = _PHONE_RE.sub("[REDACTED_PHONE]", text)
        return text