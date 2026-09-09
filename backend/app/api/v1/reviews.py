from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...database import get_db
from ...models import Context, Interaction, Review, User
from ...schemas.review import (
        ReviewDecision,
        ReviewDetail,
        ReviewListItem,
)
from ...services.audit import log_action
from ...services.hitl_service import decide_review
from ..deps import get_current_user, require_roles

router = APIRouter(prefix="/reviews", tags=["reviews"])

REVIEWER_ROLES = ("admin", "reviewer")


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
        )


@router.get("", response_model=list[ReviewListItem])
def list_reviews(
        status_filter: Optional[str] = Query(None, alias="status"),
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=200),
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        """HITL queue. status in pending_review|approved|rejected|edited."""
        q = db.query(Review).join(Interaction)
        if status_filter:
                q = q.filter(Interaction.status == status_filter)
        q = q.order_by(Interaction.created_at.asc()).offset(skip).limit(limit)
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
        payload: Optional[ReviewDecision] = None,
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
        return _review_detail(db, review)


@router.post("/{review_id}/reject", response_model=ReviewDetail)
def reject_review(
        review_id: UUID,
        payload: Optional[ReviewDecision] = None,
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
        return _review_detail(db, review)


@router.post("/{review_id}/edit", response_model=ReviewDetail)
def edit_review(
        review_id: UUID,
        payload: ReviewDecision,
        user: User = Depends(require_roles(*REVIEWER_ROLES)),
        db: Session = Depends(get_db),
):
        review = db.get(Review, review_id)
        if review is None:
                raise HTTPException(status_code=404, detail="Review not found")
        if review.decision:
                raise HTTPException(status_code=409, detail="Already decided")
        if not payload.edited_response:
                raise HTTPException(status_code=422, detail="edited_response required")
        interaction = decide_review(db, review, user, "edit",
                                    edited_response=payload.edited_response,
                                    notes=payload.notes)
        log_action(db, user, "review.edit", "review", review.id,
                   {"interaction_id": str(interaction.id)})
        return _review_detail(db, review)