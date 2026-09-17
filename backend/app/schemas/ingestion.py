from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class IngestionJobOut(BaseModel):
        id: UUID
        context_id: UUID
        user_id: UUID
        filename: str
        status: str  # queued | processing | completed | failed
        blocks: int
        chunks_indexed: int
        error: Optional[str] = None
        created_at: datetime
        finished_at: Optional[datetime] = None

        class Config:
                from_attributes = True