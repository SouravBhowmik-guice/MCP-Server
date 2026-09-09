import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Column,
        String,
        Text,
        JSON,
        DateTime,
        ForeignKey,
)

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class AuditLog(Base):
        __tablename__ = "audit_logs"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        user_id = Column(GUID, ForeignKey("users.id"), nullable=True)
        actor_email = Column(String(255), nullable=True)
        actor_role = Column(String(20), nullable=True)
        action = Column(String(64), nullable=False)  # e.g. review.approve, context.create
        target_type = Column(String(64), nullable=True)
        target_id = Column(String(128), nullable=True)
        details = Column(JSON, nullable=True)
        created_at = Column(DateTime(timezone=True), default=_utcnow)