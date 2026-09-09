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