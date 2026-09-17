import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Column,
        String,
        Text,
        Integer,
        DateTime,
        ForeignKey,
)
from sqlalchemy.orm import relationship

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class Context(Base):
        __tablename__ = "contexts"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        name = Column(String(255), nullable=False)
        description = Column(Text, nullable=True)
        owner_id = Column(GUID, ForeignKey("users.id"), nullable=False)
        metadata_json = Column(Text, nullable=True)  # JSON string for flexible metadata
        created_at = Column(DateTime(timezone=True), default=_utcnow)
        updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

        # Relationships
        documents = relationship(
                "ContextDocument", back_populates="context", cascade="all, delete-orphan"
        )
        interactions = relationship(
                "Interaction", back_populates="context", cascade="all, delete-orphan"
        )
        ingestion_jobs = relationship(
                "IngestionJob", back_populates="context", cascade="all, delete-orphan"
        )


class ContextDocument(Base):
        __tablename__ = "context_documents"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        context_id = Column(
                GUID, ForeignKey("contexts.id", ondelete="CASCADE"), nullable=False
        )
        content = Column(Text, nullable=False)
        source = Column(String(512), nullable=True)  # file name or URL
        chunk_index = Column(Integer, nullable=False, default=0)
        embedding_id = Column(String(128), nullable=True)  # ChromaDB ID reference
        created_at = Column(DateTime(timezone=True), default=_utcnow)

        # Relationships
        context = relationship("Context", back_populates="documents")