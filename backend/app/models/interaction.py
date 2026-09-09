import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Column,
        String,
        Text,
        Float,
        JSON,
        DateTime,
        ForeignKey,
)
from sqlalchemy.orm import relationship

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class Interaction(Base):
        __tablename__ = "interactions"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        context_id = Column(
                GUID, ForeignKey("contexts.id"), nullable=False
        )
        user_id = Column(GUID, ForeignKey("users.id"), nullable=False)
        query = Column(Text, nullable=False)
        retrieved_context = Column(Text, nullable=True)
        prompt = Column(Text, nullable=True)  # final prompt sent to model
        model = Column(String(128), nullable=True)
        model_response = Column(Text, nullable=True)
        raw_response = Column(Text, nullable=True)
        status = Column(
                String(20), nullable=False, default="completed"
        )  # completed|pending_review|approved|rejected|edited
        confidence = Column(Float, nullable=True)
        flagged_reasons = Column(JSON, nullable=True)  # list of reason strings
        created_at = Column(DateTime(timezone=True), default=_utcnow)

        # Relationships
        context = relationship("Context", back_populates="interactions")
        reviews = relationship(
                "Review", back_populates="interaction", cascade="all, delete-orphan"
        )