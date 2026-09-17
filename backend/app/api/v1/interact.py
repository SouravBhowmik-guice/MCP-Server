import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_dependency
from ...database import SessionLocal, get_db
from ...models import Context, Interaction, User
from ...schemas.interaction import (
        BatchInteractionItem,
        BatchInteractionRequest,
        BatchInteractionResponse,
        InteractionRequest,
        InteractionResponse,
)
from ...services import context_engine, hitl_service
from ...services.audit import log_action
from ...services.metrics import (
        FLAGGED_INTERACTIONS,
        INTERACTIONS,
        INTERACTION_DURATION,
        MODEL_CALLS,
        MODEL_DURATION,
        _Timer,
        duration,
)
from ...services.model_service import complete, complete_stream
from ..deps import get_current_user

router = APIRouter(tags=["interaction"])


@router.post("/interact", response_model=InteractionResponse,
             dependencies=[Depends(rate_limit_dependency)])
def interact(
        payload: InteractionRequest,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        """Primary interaction endpoint.

        Retrieves relevant context → injects into prompt → calls model →
        runs HITL rules → returns the response or marks for human review.

        Sync def on purpose (BUG-4/FRAG-6): FastAPI runs sync handlers in a
        threadpool, so the blocking work here — SQLAlchemy calls, semantic
        search (sentence-transformers embedding + ChromaDB), HITL rules — never
        blocks the event loop. The async model call is awaited via a fresh
        loop in this worker thread.
        """
        # Track end-to-end latency for every terminal path via try/finally.
        _interaction_timer = _Timer(INTERACTION_DURATION)
        try:
                return _interact_inner(payload, user, db)
        finally:
                _interaction_timer.__exit__(None, None, None)


def _get_context_or_404(db: Session, context_id) -> Context:
        ctx = db.get(Context, context_id)
        if ctx is None:
                raise HTTPException(status_code=404, detail="Context not found")
        return ctx


def _retrieve(ctx: Context, query: str) -> str:
        """Semantic retrieval + token-budget truncation shared by all paths."""
        top_hits = context_engine.search(ctx.id, query, top_k=5)
        retrieved = "\n\n".join(f"[{h['source']}] {h['content']}" for h in top_hits)

        if _estimate_tokens(retrieved) > settings.MAX_CONTEXT_TOKENS:
                # middle-out truncation: keep head & tail within the token budget.
                # MAX_CONTEXT_TOKENS is a TOKEN budget (heuristically ~4 chars/token
                # for English), not a character count (BUG-2).
                budget_chars = settings.MAX_CONTEXT_TOKENS * 4
                head = retrieved[: budget_chars // 2]
                tail = retrieved[-budget_chars // 2 :]
                retrieved = head + "\n...[truncated]...\n" + tail
        return retrieved


def _persist_and_respond(
        ctx: Context,
        user: User,
        db: Session,
        query: str,
        retrieved: str,
        result,
        flags: list,
        flagged: bool,
) -> InteractionResponse:
        """Persist an interaction and return the API response for one query."""
        from ...services import model_service as ms

        prompt_text = (
                f"System: {ms.get_system_prompt()}\n\n"
                f"Context: {retrieved[:2000]}\n\n"
                f"Query: {query}"
        )
        interaction = Interaction(
                context_id=ctx.id,
                user_id=user.id,
                query=query,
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
                INTERACTIONS.labels(outcome="completed").inc()
                return InteractionResponse(
                        interaction_id=interaction.id,
                        response_text=result.text,
                        status="completed",
                        confidence=result.confidence,
                )

        interaction.status = "pending_review"
        db.add(interaction)
        db.commit()
        db.refresh(interaction)
        hitl_service.create_review(db, interaction)
        log_action(db, user, "interaction.flagged", "interaction", interaction.id,
                   {"flags": flags})
        INTERACTIONS.labels(outcome="pending_review").inc()
        # Record each flag so hot-flag categories are visible in Grafana
        for flag in (flags or []):
                FLAGGED_INTERACTIONS.labels(reason=flag).inc()
        return InteractionResponse(
                interaction_id=interaction.id,
                response_text=result.text,
                status="pending_review",
                flagged_reasons=flags,
                confidence=result.confidence,
                message="This response is under human review.",
        )


def _interact_inner(
        payload: InteractionRequest,
        user: User,
        db: Session,
):
        ctx = _get_context_or_404(db, payload.context_id)
        retrieved = _retrieve(ctx, payload.query)

        if _estimate_tokens(retrieved) > settings.MAX_CONTEXT_TOKENS:
                # middle-out truncation: keep head & tail within the token budget.
                # MAX_CONTEXT_TOKENS is a TOKEN budget (heuristically ~4 chars/token
                # for English), not a character count (BUG-2).
                budget_chars = settings.MAX_CONTEXT_TOKENS * 4
                head = retrieved[: budget_chars // 2]
                tail = retrieved[-budget_chars // 2 :]
                retrieved = head + "\n...[truncated]...\n" + tail

        # 2. Model call
        try:
                # complete() is async; run it on a fresh loop in this worker
                # thread (safe: no event loop is running in a sync route).
                with duration(MODEL_DURATION):
                        result = asyncio.run(complete(payload.query, retrieved))
                MODEL_CALLS.labels(status="success").inc()
        except RuntimeError as exc:
                MODEL_CALLS.labels(status="error").inc()
                INTERACTIONS.labels(outcome="error").inc()
                # Persist the failed interaction for observability (BUG-3):
                # an errored interaction is "error", NOT "completed" — a poller
                # must be able to distinguish failure from a successful empty
                # response.
                db.add(Interaction(
                        context_id=ctx.id, user_id=user.id, query=payload.query,
                        retrieved_context=retrieved, model=settings.MODEL_NAME,
                        status="error", flagged_reasons=["model_error"],
                ))
                db.commit()
                raise HTTPException(status_code=502, detail=str(exc)) from exc

        # 3. HITL rule evaluation + persist
        flags, flagged = hitl_service.evaluate_rules(
                db, payload.query, result.text, result.confidence
        )
        return _persist_and_respond(
                ctx, user, db, payload.query, retrieved, result, flags, flagged
        )


@router.post("/interact/batch", response_model=BatchInteractionResponse,
             dependencies=[Depends(rate_limit_dependency)])
def interact_batch(
        payload: BatchInteractionRequest,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        """Run several queries against one context.

        Architecture: the request's DB session stays on the calling thread —
        retrieval, HITL rule evaluation, and persistence are all serial on it,
        so no session is shared across threads. Only the *model calls* (pure
        network I/O, no DB) run concurrently, capped by `max_parallel`
        (1..8). A failing query fails that item only, never the whole batch.
        """
        ctx = _get_context_or_404(db, payload.context_id)

        # 1. Serial: build the (query, retrieved_context) units on this session.
        units = []
        for query in payload.queries:
                units.append((query, _retrieve(ctx, query)))

        # 2. Concurrent: run the model calls (no DB touched inside).
        async def _all_model_calls():
                sem = asyncio.Semaphore(max(1, min(payload.max_parallel or 4, 8)))

                async def _call(query, retrieved):
                        async with sem:
                                try:
                                        with duration(MODEL_DURATION):
                                                return query, retrieved, await complete(query, retrieved), None
                                except RuntimeError as exc:
                                        return query, retrieved, None, str(exc)

                return await asyncio.gather(*(_call(q, r) for q, r in units))

        completed = asyncio.run(_all_model_calls())

        # 3. Serial: HITL + persist each outcome.
        results = []
        for query, retrieved, result, model_error in completed:
                if model_error is not None:
                        MODEL_CALLS.labels(status="error").inc()
                        INTERACTIONS.labels(outcome="error").inc()
                        db.add(Interaction(
                                context_id=ctx.id, user_id=user.id, query=query,
                                retrieved_context=retrieved, model=settings.MODEL_NAME,
                                status="error", flagged_reasons=["model_error"],
                        ))
                        db.commit()
                        results.append(BatchInteractionItem(
                                query=query, status="error", error=model_error,
                        ))
                        continue
                MODEL_CALLS.labels(status="success").inc()
                flags, flagged = hitl_service.evaluate_rules(
                        db, query, result.text, result.confidence
                )
                resp = _persist_and_respond(
                        ctx, user, db, query, retrieved, result, flags, flagged,
                )
                results.append(BatchInteractionItem(
                        query=query, status=resp.status,
                        interaction_id=resp.interaction_id,
                        response_text=resp.response_text,
                        confidence=resp.confidence,
                        flagged_reasons=resp.flagged_reasons,
                ))

        return BatchInteractionResponse(results=results, context_id=ctx.id)


@router.post("/interact/stream", dependencies=[Depends(rate_limit_dependency)])
def interact_stream(
        payload: InteractionRequest,
        user: User = Depends(get_current_user),
):
        """Stream the model's response as Server-Sent Events.

        Events (SSE, `data: <json>` each):
          start  {"context_id": ...}
          delta  {"text": "<incremental chunk>"}
          done   {InteractionResponse fields}

        HITL still applies: the final `done` event carries the released outcome,
        which may be `pending_review` with its flagged reasons.
        """
        db = SessionLocal()
        try:
                return StreamingResponse(
                        _stream_events(payload, user, db),
                        media_type="text/event-stream",
                        headers={"Cache-Control": "no-cache",
                                 "X-Accel-Buffering": "no"},
                )
        except Exception:
                db.close()
                raise


async def _stream_events(payload: InteractionRequest, user: User, db: Session):
        from ...services.model_service import ModelResult

        def _send(data) -> str:
                return f"data: {json.dumps(data)}\n\n"

        ctx = db.get(Context, payload.context_id)
        if ctx is None:
                yield _send({"error": "Context not found", "status": "error"})
                db.close()
                return
        retrieved = _retrieve(ctx, payload.query)
        yield _send({"context_id": str(ctx.id), "event": "start"})

        # 1. Stream the raw model output.
        stream = None
        try:
                with duration(MODEL_DURATION):
                        stream = await complete_stream(payload.query, retrieved)
                        deltas = []
                        async for chunk in stream:
                                deltas.append(chunk)
                                yield _send({"text": chunk, "event": "delta"})
                        full = "".join(deltas)
                MODEL_CALLS.labels(status="success").inc()
        except Exception as exc:
                MODEL_CALLS.labels(status="error").inc()
                INTERACTIONS.labels(outcome="error").inc()
                db.add(Interaction(
                        context_id=ctx.id, user_id=user.id, query=payload.query,
                        retrieved_context=retrieved, model=settings.MODEL_NAME,
                        status="error", flagged_reasons=["model_error"],
                ))
                db.commit()
                yield _send({"error": str(exc), "status": "error"})
                db.close()
                return
        finally:
                if stream is not None:
                        await stream.close()

        # 2. HITL rules on the complete text, persist, report outcome.
        flags, flagged = hitl_service.evaluate_rules(db, payload.query, full, 0.5)
        resp = _persist_and_respond(
                ctx, user, db, payload.query, retrieved,
                ModelResult(text=full, confidence=0.5), flags, flagged,
        )
        yield _send({"event": "done", **resp.model_dump(mode="json")})
        db.close()


def _estimate_tokens(text: str, chars_per_token: int = 4) -> int:
        """Rough token estimate without pulling in tiktoken.

        English text averages ~4 chars/token (OpenAI's rule of thumb). Good
        enough for a conservative truncation budget; keeps the request within
        the model's context window without falsely claiming precision.
        """
        if not text:
                return 0
        return (len(text) + chars_per_token - 1) // chars_per_token