from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_user_factory
from ...database import get_db
from ...models import Context, Interaction, Review, User
from ...schemas.review import (
        EscalationRequest,
        ReviewDetail,
        ReviewEdit,
        ReviewListItem,
        ReviewNotes,
)
from ...services.audit import log_action
from ...services.events import hub
from ...services.hitl_service import decide_review
from ...services.metrics import ESCALATED_QUEUE_DEPTH, REVIEW_DECISIONS, REVIEW_QUEUE_DEPTH
from ..deps import get_current_user, require_roles

_review_rate_limit = Depends(rate_limit_user_factory(settings.RATE_LIMIT_PER_MINUTE, "reviews"))

router = APIRouter(prefix="/reviews", tags=["reviews"], dependencies=[_review_rate_limit])

REVIEWER_ROLES = ("admin", "reviewer")


def _refresh_queue_depths(db: Session) -> None:
        """Update the Prometheus gauges for pending and escalated review counts."""
        pending = db.query(Review).join(Interaction).filter(
                Interaction.status == "pending_review", Review.escalated.is_(False)
        ).count()
        escalated = db.query(Review).filter(Review.escalated.is_(True), Review.decision.is_(None)).count()
        REVIEW_QUEUE_DEPTH.set(pending)
        ESCALATED_QUEUE_DEPTH.set(escalated)


def _review_list_item(db: Session, review: Review, interaction: Interaction, ctx_name) -> ReviewListItem:
        return ReviewListItem(
                id=review.id,
                interaction_id=interaction.id,
                status=interaction.status,
                created_at=interaction.created_at,
                query=interaction.query,
                model_response=interaction.model_response,
                confidence=interaction.confidence,
                flagged_reasons=interaction.flagged_reasons or [],
                context_name=ctx_name,
                escalated=review.escalated,
                escalated_at=review.escalated_at,
                escalated_to=review.escalated_to,
                escalation_note=review.escalation_note,
        )


def _review_detail(db: Session, review: Review) -> ReviewDetail:
        interaction: Interaction = review.interaction
        ctx = db.get(Context, interaction.context_id)
        reviewer = db.get(User, review.reviewed_by) if review.reviewed_by else None
        return ReviewDetail(
                id=review.id,
                interaction_id=interaction.id,
                status=interaction.status,
                created_at=interaction.created_at,
                query=interaction.query,
                retrieved_context=interaction.retrieved_context,
                model_response=interaction.model_response,
                confidence=interaction.confidence,
                flagged_reasons=interaction.flagged_reasons or [],
                context_name=ctx.name if ctx else None,
                decision=review.decision,
                reviewed_by=reviewer.email if reviewer else None,
                notes=review.notes,
                edited_response=review.edited_response,
                reviewed_at=review.reviewed_at,
                escalated=review.escalated,
                escalated_at=review.escalated_at,
                escalated_to=review.escalated_to,
                escalation_note=review.escalation_note,
        )


@router.get("", response_model=list[ReviewListItem])
def list_reviews(
        status_filter: Optional[str] = Query(None, alias="status"),
        escalated: Optional[bool] = Query(None),
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=200),
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        """HITL queue. status in pending_review|approved|rejected|edited.

        `escalated=true` returns only escalated (senior-reviewer) items;
        `escalated=false` excludes them from the regular queue. By default
        escalated items are ordered first so they surface ahead of the queue.
        """
        q = db.query(Review).join(Interaction)
        if status_filter:
                q = q.filter(Interaction.status == status_filter)
        if escalated is not None:
                q = q.filter(Review.escalated.is_(escalated))
        q = q.order_by(
                Review.escalated.desc(), Interaction.created_at.asc()
        ).offset(skip).limit(limit)
        out = []
        for review in q.all():
                interaction = review.interaction
                ctx = db.get(Context, interaction.context_id)
                out.append(_review_list_item(db, review, interaction, ctx.name if ctx else None))
        return out


@router.get("/mine", response_model=list[ReviewListItem])
def my_reviews(
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        q = db.query(Review).filter(Review.reviewed_by == user.id).order_by(Review.reviewed_at.desc())
        out = []
        for review in q.all():
                interaction = review.interaction
                ctx = db.get(Context, interaction.context_id)
                out.append(_review_list_item(db, review, interaction, ctx.name if ctx else None))
        return out


@router.get("/{review_id}", response_model=ReviewDetail)
def get_review(
        review_id: UUID,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        log_action(db, user, "review.view", "review", review.id)
        return _review_detail(db, review)


@router.post("/{review_id}/approve", response_model=ReviewDetail)
def approve_review(
        review_id: UUID,
        payload: Optional[ReviewNotes] = None,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        if review.decision:
                raise HTTPException(status_code=409, detail="Already decided")
        interaction = decide_review(db, review, user, "approve",
                                    notes=payload.notes if payload else None)
        log_action(db, user, "review.approve", "review", review.id,
                   {"interaction_id": str(interaction.id)})
        REVIEW_DECISIONS.labels(decision="approve").inc()
        _refresh_queue_depths(db)
        return _review_detail(db, review)


@router.post("/{review_id}/reject", response_model=ReviewDetail)
def reject_review(
        review_id: UUID,
        payload: Optional[ReviewNotes] = None,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        if review.decision:
                raise HTTPException(status_code=409, detail="Already decided")
        interaction = decide_review(db, review, user, "reject",
                                    notes=payload.notes if payload else None)
        log_action(db, user, "review.reject", "review", review.id,
                   {"interaction_id": str(interaction.id)})
        REVIEW_DECISIONS.labels(decision="reject").inc()
        _refresh_queue_depths(db)
        return _review_detail(db, review)


@router.post("/{review_id}/edit", response_model=ReviewDetail)
def edit_review(
        review_id: UUID,
        payload: ReviewEdit,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        if review.decision:
                raise HTTPException(status_code=409, detail="Already decided")
        interaction = decide_review(db, review, user, "edit",
                                    edited_response=payload.edited_response,
                                    notes=payload.notes)
        log_action(db, user, "review.edit", "review", review.id,
                   {"interaction_id": str(interaction.id)})
        REVIEW_DECISIONS.labels(decision="edit").inc()
        _refresh_queue_depths(db)
        return _review_detail(db, review)


@router.post("/{review_id}/escalate", response_model=ReviewDetail)
def escalate_review(
        review_id: UUID,
        payload: Optional[EscalationRequest] = None,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        """Route an uncertain review to a senior reviewer / SME (safety §2.3).

        Reviewers who cannot confidently decide mark the review for escalation.
        Escalated items surface first in the queue and are audited.

        Escalation is only meaningful while the review is undecided (FRAG-3):
        once approved/rejected/edited, the decision stands and re-escalation is
        rejected rather than resurrecting a resolved item into the senior queue.
        """
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        if review.decision:
                raise HTTPException(status_code=409, detail="Already decided")
        if review.escalated:
                raise HTTPException(status_code=409, detail="Already escalated")

        from datetime import datetime, timezone
        review.escalated = True
        review.escalated_at = datetime.now(timezone.utc)
        if payload:
                review.escalated_to = payload.escalated_to
                review.escalation_note = payload.note
        db.commit()
        db.refresh(review)
        log_action(db, user, "review.escalate", "review", review.id,
                   {"escalated_to": review.escalated_to,
                    "interaction_id": str(review.interaction_id)})
        REVIEW_DECISIONS.labels(decision="escalate").inc()
        _refresh_queue_depths(db)
        hub.publish("reviews", {
                "event": "review.escalated",
                "interaction_id": str(review.interaction_id),
                "escalated_to": review.escalated_to,
        })
        return _review_detail(db, review)