import uuid
from datetime import datetime, timezone

from sqlalchemy import (
        Column,
        String,
        Boolean,
        DateTime,
        Text,
)

from ..database import Base, GUID


def _utcnow():
        return datetime.now(timezone.utc)


class User(Base):
        __tablename__ = "users"

        id = Column(GUID, primary_key=True, default=uuid.uuid4)
        email = Column(String(255), unique=True, nullable=False, index=True)
        full_name = Column(String(255), nullable=True)
        hashed_password = Column(Text, nullable=False)
        role = Column(String(20), nullable=False, default="user")  # admin | reviewer | user
        is_active = Column(Boolean, default=True)
        created_at = Column(DateTime(timezone=True), default=_utcnow)