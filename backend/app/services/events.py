"""Real-time events: SSE subscriber fan-out + webhook delivery.

Two consumers of the same published events:
  1. Browser subscribers (SSE) — reviewers get queue updates as reviews are
     created/decided/escalated so the dashboard updates without polling.
  2. Webhooks — a configured endpoint (e.g. Slack, a CI safety gate) receives
     the same payload as an HTTP POST.

Events are a fire-and-forget broadcast; publishing never blocks the request
that caused them. The hub is process-local (fine for a single backend replica;
multi-replica deployments would swap this for Redis pub/sub).
"""
import asyncio
import logging
import threading
from collections import defaultdict

import httpx

from ..config import settings

logger = logging.getLogger(__name__)


class EventHub:
        def __init__(self):
                self._channels: dict[str, set[asyncio.Queue]] = defaultdict(set)
                self._lock = threading.RLock()

        # ── subscriber management (SSE) ────────────────────────────────
        def subscribe(self, channel: str, queue: asyncio.Queue) -> None:
                with self._lock:
                        self._channels[channel].add(queue)

        def unsubscribe(self, channel: str, queue: asyncio.Queue) -> None:
                with self._lock:
                        self._channels[channel].discard(queue)
                        if not self._channels[channel]:
                                self._channels.pop(channel, None)

        # ── publish ────────────────────────────────────────────────────
        def publish(self, channel: str, event: dict, *, notify_webhooks: bool = True) -> None:
                """Enqueue `event` for every subscriber of `channel`."""
                with self._lock:
                        queues = list(self._channels.get(channel, ()))
                for q in queues:
                        try:
                                q.put_nowait(event)
                        except Exception:  # pragma: no cover — full/closed queue
                                self.unsubscribe(channel, q)
                if notify_webhooks:
                        _deliver_webhooks.deliver(channel, event)

        def announce(self, channel: str) -> None:
                """Flush a 'heartbeat' so a fresh subscriber unblocks."""
                with self._lock:
                        queues = list(self._channels.get(channel, ()))
                for q in queues:
                        try:
                                q.put_nowait({"event": "heartbeat"})
                        except Exception:  # pragma: no cover
                                self.unsubscribe(channel, q)


hub = EventHub()


# ── Webhook delivery (async, fire-and-forget) ─────────────────────────
class _WebhookDeliverer:
        """Post each event to every configured webhook URL.

        Built on a private event loop + thread so a slow or down webhook never
        blocks application threads. Failures are logged and counted in
        Prometheus but do not raise.
        """
        def __init__(self):
                self._loop: asyncio.AbstractEventLoop | None = None
                self._thread: threading.Thread | None = None
                self._lock = threading.Lock()

        def _ensure_loop(self) -> asyncio.AbstractEventLoop:
                with self._lock:
                        if self._loop is None or self._loop.is_closed():
                                self._loop = asyncio.new_event_loop()
                                self._thread = threading.Thread(
                                        target=self._loop.run_forever, daemon=True,
                                        name="webhook-loop",
                                )
                                self._thread.start()
                        return self._loop

        def deliver(self, channel: str, event: dict) -> None:
                if not settings.WEBHOOK_ENABLED:
                        return
                urls = [u.strip() for u in settings.WEBHOOK_URLS.split(",") if u.strip()]
                if not urls:
                        return
                loop = self._ensure_loop()
                try:
                        asyncio.run_coroutine_threadsafe(
                                self._deliver_all(channel, event, urls), loop
                        )
                except Exception:  # pragma: no cover
                        logger.exception("Failed to schedule webhook delivery")

        async def _deliver_all(self, channel: str, event: dict, urls: list[str]) -> None:
                from .metrics import WEBHOOK_DELIVERIES

                payload = {"channel": channel, "event": event}
                async with httpx.AsyncClient(timeout=5.0) as client:
                        for url in urls:
                                try:
                                        resp = await client.post(url, json=payload)
                                        logger.info("Webhook %s → %d", url, resp.status_code)
                                        WEBHOOK_DELIVERIES.labels(result="success").inc()
                                except Exception as exc:
                                        WEBHOOK_DELIVERIES.labels(result="error").inc()
                                        logger.warning("Webhook delivery to %s failed: %s", url, exc)
                                        continue


_deliver_webhooks = _WebhookDeliverer()


def shutdown_webhooks() -> None:
        """Stop the webhook loop (called on app shutdown)."""
        deliverer = _deliver_webhooks
        loop = deliverer._loop
        if loop is not None and not loop.is_closed():
                loop.call_soon_threadsafe(loop.stop)
                if deliverer._thread is not None:
                        deliverer._thread.join(timeout=2.0)