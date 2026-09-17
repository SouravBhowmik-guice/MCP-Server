import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import jwt, JWTError
from passlib.context import CryptContext

from ..config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
        return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
        return pwd_context.verify(plain, hashed)


def _create_token(subject: str, token_type: str, expires_delta: timedelta) -> str:
        now = datetime.now(timezone.utc)
        payload = {
                "sub": str(subject),
                "type": token_type,
                "iat": now,
                "exp": now + expires_delta,
                # Unique token id: guarantees rotation/re-issuance produces a
                # distinct token even within the same iat/exp second (iat has
                # second resolution, so identical payloads otherwise collide).
                "jti": str(uuid.uuid4()),
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_access_token(subject: str) -> str:
        return _create_token(
                subject,
                "access",
                timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        )


def create_refresh_token(subject: str) -> str:
        return _create_token(
                subject,
                "refresh",
                timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )


def decode_token(token: str, expected_type: Optional[str] = None) -> Optional[dict[str, Any]]:
        """Decode and validate a token. Returns payload or None if invalid."""
        try:
                payload = jwt.decode(
                        token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
                )
        except JWTError:
                return None
        if expected_type and payload.get("type") != expected_type:
                return None
        return payload