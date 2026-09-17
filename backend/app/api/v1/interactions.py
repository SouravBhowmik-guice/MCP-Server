from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_user_factory
from ...database import get_db
from ...models import Interaction, User
from ...schemas.interaction import InteractionResult
from ...services.audit import log_action
from ..deps import get_current_user

_interaction_rate_limit = Depends(rate_limit_user_factory(settings.RATE_LIMIT_PER_MINUTE, "interactions"))

router = APIRouter(prefix="/interactions", tags=["interactions"], dependencies=[_interaction_rate_limit])

REVIEWER_ROLES = ("admin", "reviewer")


def _require_access(user: User, interaction: Interaction) -> None:
        """Allow the owning user or any reviewer/admin to read an interaction."""
        if user.id == interaction.user_id:
                return
        if user.role in REVIEWER_ROLES:
                return
        raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this interaction",
        )


@router.get("/{interaction_id}/result", response_model=InteractionResult)
def get_result(
        interaction_id: UUID,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        """Poll the final HITL result of an interaction.

        Returns `ready: false` while the interaction is still under human review.
        Once a reviewer decides (approve / reject / edit), `ready` flips to true
        and `response_text` carries the released response.
        """
        interaction = db.get(Interaction, interaction_id)
        if interaction is None:
                raise HTTPException(status_code=404, detail="Interaction not found")

        _require_access(user, interaction)

        review = interaction.reviews[0] if interaction.reviews else None
        ready = interaction.status != "pending_review"

        response_text = None
        decision = review.decision if review else None
        reviewed_by = None
        reviewed_at = review.reviewed_at if review else None

        if ready:
                if interaction.status == "edited" and review and review.edited_response:
                        response_text = review.edited_response
                else:
                        response_text = interaction.model_response
                if review and review.reviewed_by:
                        reviewed_by = db.get(User, review.reviewed_by).email

        message = "" if ready else "This response is under human review."

        return InteractionResult(
                interaction_id=interaction.id,
                status=interaction.status,
                ready=ready,
                response_text=response_text,
                decision=decision,
                reviewed_by=reviewed_by,
                reviewed_at=reviewed_at,
                flagged_reasons=interaction.flagged_reasons,
                message=message,
        )
