import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class IngestionJob(Base):
        """Background file-ingestion job (chunk + embed off the HTTP path).

        The endpoint returns immediately with the job id; processing happens on
        a worker thread so a large upload doesn't block the request (and the
        client can poll status like it polls HITL interactions). `blocks` is an
        in-memory artifact — the DB row persists the status/outcome; in-flight
        jobs are marked failed on a server restart so nothing silently stalls.
        """
        __tablename__ = "ingestion_jobs"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        context_id = Column(GUID, ForeignKey("contexts.id"), nullable=False)
        user_id = Column(GUID, ForeignKey("users.id"), nullable=False)
        filename = Column(String(512), nullable=False)
        status = Column(
                String(20), nullable=False, default="queued"
        )  # queued|processing|completed|failed
        blocks = Column(Integer, nullable=False, default=0)
        chunks_indexed = Column(Integer, nullable=False, default=0)
        error = Column(Text, nullable=True)
        created_at = Column(DateTime(timezone=True), default=_utcnow)
        finished_at = Column(DateTime(timezone=True), nullable=True)

        context = relationship("Context", back_populates="ingestion_jobs")