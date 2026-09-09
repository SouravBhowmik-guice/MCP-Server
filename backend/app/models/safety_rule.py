import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Column,
        String,
        Text,
        Boolean,
        Float,
        DateTime,
)

from ..database import Base


def _utcnow():
        return datetime.now(timezone.utc)


class SafetyRule(Base):
        __tablename__ = "safety_rules"

        id = Column(String(64), primary_key=True)  # human-readable key, e.g. "deny_keywords"
        name = Column(String(255), nullable=False)
        rule_type = Column(String(32), nullable=False)  # keyword | confidence | random | harm
        pattern = Column(Text, nullable=True)  # comma-separated keywords or regex
        threshold = Column(Float, nullable=True)  # for confidence rules
        enabled = Column(Boolean, default=True)
        created_at = Column(DateTime(timezone=True), default=_utcnow)