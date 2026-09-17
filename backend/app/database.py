from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
import uuid

from .config import settings


class GUID(TypeDecorator):
    """Platform-independent UUID type: PG UUID on Postgres, CHAR(36) elsewhere."""

    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return value
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return value
        return uuid.UUID(value) if not isinstance(value, uuid.UUID) else value


class Base(DeclarativeBase):
    """Base class for all ORM models."""


def _build_engine():
    url = settings.DATABASE_URL
    if url.startswith("postgresql://"):
        # Use psycopg v3 driver dialect
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return create_engine(url, pool_pre_ping=True)
    # SQLite (default for quick local dev — set DATABASE_URL to a sqlite:// path.)
    if url.startswith("sqlite:///"):
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
    # Anything else (e.g. still-default postgres) → bundled SQLite fallback.
    return create_engine(
        settings.DATABASE_URL_FALLBACK,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables. Called on application startup and by seed script.

    In production, schema changes should go through Alembic
    (`backend/alembic/`, `alembic upgrade head`) which is the source of truth.
    `create_all` here is a dev/test convenience — it is idempotent and a no-op
    on an Alembic-managed schema that already matches the models.
    """
    from . import models  # noqa: F401  (import for side-effect: register tables)

    Base.metadata.create_all(bind=engine)