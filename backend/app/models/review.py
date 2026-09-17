import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Boolean,
        Column,
        String,
        Text,
        DateTime,
        ForeignKey,
)
from sqlalchemy.orm import relationship

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class Review(Base):
        __tablename__ = "reviews"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        interaction_id = Column(
                GUID, ForeignKey("interactions.id", ondelete="CASCADE"),
                nullable=False,
        )
        reviewed_by = Column(GUID, ForeignKey("users.id"), nullable=True)
        decision = Column(String(20), nullable=True)  # approve | reject | edit
        edited_response = Column(Text, nullable=True)
        notes = Column(Text, nullable=True)
        reviewed_at = Column(DateTime(timezone=True), nullable=True)

        # Escalation (Dev & safety rules §2.3) — reviewer signals uncertainty
        # and routes the review to a senior reviewer / subject matter expert.
        escalated = Column(Boolean, nullable=False, default=False)
        escalated_at = Column(DateTime(timezone=True), nullable=True)
        escalated_to = Column(String(255), nullable=True)  # senior reviewer / SME
        escalation_note = Column(Text, nullable=True)

        # Relationships
        interaction = relationship("Interaction", back_populates="reviews")