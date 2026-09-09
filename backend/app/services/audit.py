"""Audit trail logging helper (per Dev rules §2.2.5)."""
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import AuditLog, User


def log_action(
        db: Session,
        user: Optional[User],
        action: str,
        target_type: Optional[str] = None,
        target_id: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
):
        entry = AuditLog(
                user_id=user.id if user else None,
                actor_email=user.email if user else "system",
                actor_role=user.role if user else "system",
                action=action,
                target_type=target_type,
                target_id=str(target_id) if target_id else None,
                details=details or {},
        )
        db.add(entry)
        db.commit()