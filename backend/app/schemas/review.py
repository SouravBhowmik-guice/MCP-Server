from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class ReviewOut(BaseModel):
        id: UUID
        interaction_id: UUID
        decision: Optional[str] = None
        edited_response: Optional[str] = None
        notes: Optional[str] = None
        reviewed_at: Optional[datetime] = None
        escalated: bool = False
        escalated_at: Optional[datetime] = None
        escalated_to: Optional[str] = None
        escalation_note: Optional[str] = None

        class Config:
                from_attributes = True


class EscalationRequest(BaseModel):
        """Body for escalation — reviewer is uncertain and routes the review up."""
        note: Optional[str] = None
        escalated_to: Optional[str] = None


class ReviewEdit(BaseModel):
        """Body for edit — the action lives in the URL (`/edit`)."""
        edited_response: str
        notes: Optional[str] = None


class ReviewNotes(BaseModel):
        """Optional body for approve/reject — the action lives in the URL."""
        notes: Optional[str] = None


class ReviewListItem(BaseModel):
        id: UUID
        interaction_id: UUID
        status: str  # pending_review | approved | rejected | edited
        created_at: datetime
        query: str
        model_response: Optional[str]
        confidence: Optional[float]
        flagged_reasons: list[Any] = []
        context_name: Optional[str] = None
        escalated: bool = False
        escalated_at: Optional[datetime] = None
        escalated_to: Optional[str] = None
        escalation_note: Optional[str] = None


class ReviewDetail(BaseModel):
        id: UUID
        interaction_id: UUID
        status: str
        created_at: datetime
        query: str
        retrieved_context: Optional[str]
        model_response: Optional[str]
        confidence: Optional[float]
        flagged_reasons: list[Any] = []
        context_name: Optional[str] = None
        decision: Optional[str] = None
        reviewed_by: Optional[str] = None
        notes: Optional[str] = None
        edited_response: Optional[str] = None
        reviewed_at: Optional[datetime] = None
        escalated: bool = False
        escalated_at: Optional[datetime] = None
        escalated_to: Optional[str] = None
        escalation_note: Optional[str] = None