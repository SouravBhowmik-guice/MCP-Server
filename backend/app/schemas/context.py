from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class ContextCreate(BaseModel):
        name: str = Field(..., min_length=1, max_length=255)
        description: Optional[str] = None
        metadata_json: dict[str, Any] = {}


class ContextUpdate(BaseModel):
        name: Optional[str] = None
        description: Optional[str] = None
        metadata_json: Optional[dict[str, Any]] = None


class ContextOut(BaseModel):
        id: UUID
        name: str
        description: Optional[str]
        owner_id: UUID
        metadata_json: Optional[Any]
        document_count: int = 0
        chunk_count: int = 0
        created_at: datetime
        updated_at: datetime

        class Config:
                from_attributes = True


class DocumentCreate(BaseModel):
        content: str = Field(..., min_length=1)
        source: Optional[str] = None


class DocumentOut(BaseModel):
        id: UUID
        content: str
        source: Optional[str]
        chunk_index: int
        created_at: datetime

        class Config:
                from_attributes = True


class SearchResult(BaseModel):
        content: str
        source: str
        distance: float