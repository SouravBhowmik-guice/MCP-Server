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

        class Config:
                from_attributes = True


class ReviewDecision(BaseModel):
        decision: str  # approve | reject | edit
        edited_response: Optional[str] = None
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