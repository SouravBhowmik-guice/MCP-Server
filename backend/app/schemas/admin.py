from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class SafetyRuleCreate(BaseModel):
        id: str
        name: str
        rule_type: str  # keyword | confidence | random | harm
        pattern: Optional[str] = None
        threshold: Optional[float] = None
        enabled: bool = True


class SafetyRuleUpdate(BaseModel):
        name: Optional[str] = None
        rule_type: Optional[str] = None
        pattern: Optional[str] = None
        threshold: Optional[float] = None
        enabled: Optional[bool] = None


class SafetyRuleOut(BaseModel):
        id: str
        name: str
        rule_type: str
        pattern: Optional[str]
        threshold: Optional[float]
        enabled: bool

        class Config:
                from_attributes = True


class StatsOut(BaseModel):
        total_interactions: int
        pending_reviews: int
        approved: int
        rejected: int
        edited: int
        completed: int
        total_contexts: int
        total_documents: int
        flag_breakdown: dict[str, int] = {}