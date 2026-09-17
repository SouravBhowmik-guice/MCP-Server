from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class InteractionRequest(BaseModel):
        context_id: UUID
        query: str


class InteractionOut(BaseModel):
        id: UUID
        context_id: UUID
        user_id: UUID
        query: str
        retrieved_context: Optional[str] = None
        model: Optional[str] = None
        model_response: Optional[str] = None
        status: str
        confidence: Optional[float] = None
        flagged_reasons: Optional[list[Any]] = None
        created_at: datetime

        class Config:
                from_attributes = True


class InteractionResponse(BaseModel):
        interaction_id: UUID
        response_text: str
        status: str  # completed | pending_review
        flagged_reasons: list[str] = []
        confidence: Optional[float] = None
        message: str = ""


class BatchInteractionRequest(BaseModel):
        """Run several queries against the same context in one request."""
        context_id: UUID
        queries: list[str]
        max_parallel: int = 4  # cap on concurrent model calls


class BatchInteractionItem(BaseModel):
        query: str
        status: str  # completed | pending_review | error
        interaction_id: Optional[UUID] = None
        response_text: Optional[str] = None
        error: Optional[str] = None
        flagged_reasons: list[str] = []
        confidence: Optional[float] = None


class BatchInteractionResponse(BaseModel):
        results: list[BatchInteractionItem]
        context_id: UUID


class InteractionResult(BaseModel):
        """Polled result of an interaction once the HITL review is decided.

        `ready` is False while the interaction is still `pending_review`; when
        True, `response_text` holds the released response (approved original,
        edited version, or the generic refusal for a rejection).
        """
        interaction_id: UUID
        status: str  # completed | pending_review | approved | rejected | edited
        ready: bool
        response_text: Optional[str] = None
        decision: Optional[str] = None
        reviewed_by: Optional[str] = None
        reviewed_at: Optional[datetime] = None
        flagged_reasons: Optional[list[Any]] = None
        message: str = ""