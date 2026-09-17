"""Server-Sent Events endpoint for live review-queue updates.

Reviewers open `GET /events/stream` and receive `review.created`,
`review.decided`, and `review.escalated` events as they happen, so the HITL
dashboard updates without polling. A short heartbeat keeps the connection and
any proxy buffers alive.
"""
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from ...models import User
from ...services.events import hub
from ..deps import get_current_user, require_roles

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/events", tags=["events"])

# How often the backend sends a comment-less keepalive across an idle stream.
_HEARTBEAT_SECONDS = 25


def _sse(payload: dict) -> str:
        return f"data: {json.dumps(payload)}\n\n"


@router.get("/stream")
async def stream_events(
        request: Request,
        user: User = Depends(get_current_user),
):
        """Live review-workflow events (reviewer/admin only)."""
        # Require a non-plain-user role: review events are sensitive.
        if user.role not in ("admin", "reviewer"):
                from fastapi import HTTPException, status
                raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Review queue events are visible to reviewers only",
                )

        queue: asyncio.Queue = asyncio.Queue(maxsize=500)

        async def event_stream():
                hub.subscribe("reviews", queue)
                try:
                        # Confirm the subscription so the client knows to render.
                        yield _sse({"event": "connected", "channels": ["reviews"]})
                        while True:
                                if await request.is_disconnected():
                                        break
                                try:
                                        event = await asyncio.wait_for(
                                                queue.get(), timeout=_HEARTBEAT_SECONDS
                                        )
                                except asyncio.TimeoutError:
                                        yield _sse({"event": "heartbeat"})
                                        continue
                                yield _sse(event)
                finally:
                        hub.unsubscribe("reviews", queue)

        return StreamingResponse(
                event_stream(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )