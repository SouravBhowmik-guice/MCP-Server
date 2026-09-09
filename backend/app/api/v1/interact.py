from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_dependency
from ...database import get_db
from ...models import Context, Interaction, User
from ...schemas.interaction import InteractionRequest, InteractionResponse
from ...services import context_engine, hitl_service
from ...services.audit import log_action
from ...services.model_service import complete
from ..deps import get_current_user

router = APIRouter(tags=["interaction"])


@router.post("/interact", response_model=InteractionResponse,
             dependencies=[Depends(rate_limit_dependency)])
async def interact(
        payload: InteractionRequest,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        """Primary interaction endpoint.

        Retrieves relevant context → injects into prompt → calls model →
        runs HITL rules → returns the response or marks for human review.
        """
        ctx = db.get(Context, payload.context_id)
        if ctx is None:
                raise HTTPException(status_code=404, detail="Context not found")

        # 1. Dynamic context injection (semantic search)
        top_hits = context_engine.search(ctx.id, payload.query, top_k=5)
        retrieved = "\n\n".join(f"[{h['source']}] {h['content']}" for h in top_hits)
        if len(retrieved) > settings.MAX_CONTEXT_TOKENS:
                # middle-out truncation: keep head & tail
                head = retrieved[: settings.MAX_CONTEXT_TOKENS // 2]
                tail = retrieved[-settings.MAX_CONTEXT_TOKENS // 2:]
                retrieved = head + "\n...[truncated]...\n" + tail

        # 2. Model call
        try:
                result = await complete(payload.query, retrieved)
        except RuntimeError as exc:
                # Persist the failed interaction for observability
                db.add(Interaction(
                        context_id=ctx.id, user_id=user.id, query=payload.query,
                        retrieved_context=retrieved, model=settings.MODEL_NAME,
                        status="completed", flagged_reasons=["model_error"],
                ))
                db.commit()
                raise HTTPException(status_code=502, detail=str(exc)) from exc

        # 3. HITL rule evaluation
        flags, flagged = hitl_service.evaluate_rules(
                db, payload.query, result.text, result.confidence
        )

        from ...services import model_service as ms
        prompt_text = (
                f"System: {ms.get_system_prompt()}\n\n"
                f"Context: {retrieved[:2000]}\n\n"
                f"Query: {payload.query}"
        )
        interaction = Interaction(
                context_id=ctx.id,
                user_id=user.id,
                query=payload.query,
                retrieved_context=retrieved,
                prompt=prompt_text,
                model=settings.MODEL_NAME,
                model_response=result.text,
                raw_response=None,
                confidence=result.confidence,
                flagged_reasons=flags or None,
        )

        if not flagged:
                interaction.status = "completed"
                db.add(interaction)
                db.commit()
                db.refresh(interaction)
                log_action(db, user, "interaction.completed", "interaction", interaction.id)
                return InteractionResponse(
                        interaction_id=interaction.id,
                        response_text=result.text,
                        status="completed",
                        confidence=result.confidence,
                )

        # Flagged → pending review
        interaction.status = "pending_review"
        db.add(interaction)
        db.commit()
        db.refresh(interaction)
        hitl_service.create_review(db, interaction)
        log_action(db, user, "interaction.flagged", "interaction", interaction.id,
                   {"flags": flags})
        return InteractionResponse(
                interaction_id=interaction.id,
                response_text=result.text,
                status="pending_review",
                flagged_reasons=flags,
                confidence=result.confidence,
                message="This response is under human review.",
        )