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
# Single-pass alternation, most-specific patterns first. Doing it in ONE
# re.sub is order-independent (no placeholder can be consumed by a later
# pattern) and each match is replaced immediately, so a placeholder never
# leaks through another regex (FRAG-2).
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SSN_RE = re.compile(r"\b\d{3}-?\d{2}-?\d{4}\b")
# Credit cards: standard 13-16 digit groupings only (4-4-4-4, 4-4-4, 4-6-5),
# NOT any run of 13-16 digits. Requires a valid Luhn checksum → kills false
# positives on order/invoice/part numbers.
_CREDIT_RE = re.compile(
        r"\b(?:\d{4}[ -]?){3}\d{2,4}\b|"
        r"(?:\b\d{4}[ -]?\d{6}[ -]?\d{5}\b)"
)
_PHONE_RE = re.compile(
        r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]?\d{4}\b"
)


def _luhn_valid(digits: str) -> bool:
        """Credit-card checksum (Luhn). Rejects digit runs that merely LOOK
        like card numbers but fail the checksum (false-positive control)."""
        total = 0
        for i, ch in enumerate(reversed(digits)):
                d = ord(ch) - 48
                if i % 2 == 1:
                        d *= 2
                        if d > 9:
                                d -= 9
                total += d
        return total % 10 == 0


def _redact_card(match: re.Match) -> str:
        digits = re.sub(r"[^0-9]", "", match.group(0))
        return "[REDACTED_CARD]" if _luhn_valid(digits) else match.group(0)


_PII_ALTERNATION = re.compile(
        "|".join(p.pattern for p in (_EMAIL_RE, _SSN_RE, _CREDIT_RE, _PHONE_RE))
)


def _replace_one(match: re.Match) -> str:
        token = match.group(0)
        if _PHONE_RE.fullmatch(token):
                return "[REDACTED_PHONE]"
        if _SSN_RE.fullmatch(token):
                return "[REDACTED_SSN]"
        if _CREDIT_RE.fullmatch(token):
                return _redact_card(match)
        if _EMAIL_RE.fullmatch(token):
                return "[REDACTED_EMAIL]"
        return token


def redact_pii(text: str) -> str:
        """Replace common PII (email, phone, SSN, credit card) with placeholders.

        Uses a single regex pass with a Luhn check on card candidates, so
        redaction is order-independent and long digit runs that are not real
        card numbers (invoice/order/part numbers) pass through untouched.
        """
        return _PII_ALTERNATION.sub(_replace_one, text)