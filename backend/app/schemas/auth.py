import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserCreate(BaseModel):
        email: str
        password: str
        full_name: Optional[str] = None
        role: str = "user"

        @field_validator("email")
        @classmethod
        def _check_email(cls, v: str) -> str:
                v = v.strip().lower()
                if not _EMAIL_RE.match(v):
                        raise ValueError("Invalid email address")
                return v


class UserLogin(BaseModel):
        email: str
        password: str

        @field_validator("email")
        @classmethod
        def _check_email(cls, v: str) -> str:
                v = v.strip().lower()
                if not _EMAIL_RE.match(v):
                        raise ValueError("Invalid email address")
                return v


class Token(BaseModel):
        access_token: str
        refresh_token: str
        token_type: str = "bearer"


class RefreshRequest(BaseModel):
        refresh_token: str


class UserOut(BaseModel):
        id: UUID
        email: str
        full_name: Optional[str] = None
        role: str
        is_active: bool
        created_at: datetime

        class Config:
                from_attributes = True