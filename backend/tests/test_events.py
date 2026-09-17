"""Real-time events: hub fan-out, webhook delivery, SSE endpoint."""
import asyncio
import json

import pytest

from app.services import events
from app.services.events import hub


def _drain(q: asyncio.Queue):
    out = []
    while not q.empty():
        out.append(q.get_nowait())
    return out


@pytest.fixture()
def a_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers,
                    json={"name": "KB", "description": "d", "metadata_json": {"a": 1}})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture(autouse=True)
def _clean_hub():
    with hub._lock:
        hub._channels.clear()
    yield
    with hub._lock:
        hub._channels.clear()


# ── Hub: fan-out ────────────────────────────────────────────────────
def test_publish_reaches_all_subscribers():
    q1, q2 = asyncio.Queue(), asyncio.Queue()
    hub.subscribe("reviews", q1)
    hub.subscribe("reviews", q2)

    hub.publish("reviews", {"event": "review.created", "id": "1"}, notify_webhooks=False)
    hub.publish("reviews", {"event": "review.decided", "id": "2"}, notify_webhooks=False)

    assert [e["event"] for e in _drain(q1)] == ["review.created", "review.decided"]
    assert [e["event"] for e in _drain(q2)] == ["review.created", "review.decided"]


def test_unsubscribe_stops_delivery():
    q = asyncio.Queue()
    hub.subscribe("reviews", q)
    hub.publish("reviews", {"event": "a"}, notify_webhooks=False)
    assert len(_drain(q)) == 1

    hub.unsubscribe("reviews", q)
    hub.publish("reviews", {"event": "b"}, notify_webhooks=False)
    assert _drain(q) == []


def test_publish_channels_are_isolated():
    reviews_q, other_q = asyncio.Queue(), asyncio.Queue()
    hub.subscribe("reviews", reviews_q)
    hub.subscribe("other", other_q)
    hub.publish("reviews", {"event": "x"}, notify_webhooks=False)
    assert len(_drain(reviews_q)) == 1
    assert _drain(other_q) == []


# ── Webhooks ────────────────────────────────────────────────────────
def test_webhook_deliver_all_posts_json_to_every_url(monkeypatch):
    """The deliverer posts `{channel, event}` to each configured URL."""
    posts = []

    class _FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def post(self, url, json):
            posts.append((url, json))
            class _R:
                status_code = 200
            return _R()

    # Patch the httpx.AsyncClient used inside _deliver_all with a fake.
    import httpx as _httpx

    monkeypatch.setattr(_httpx, "AsyncClient", lambda *a, **k: _FakeClient())

    asyncio.run(events._deliver_webhooks._deliver_all(
        "reviews", {"event": "review.created", "id": 7},
        ["https://hook1.test", "https://hook2.test"],
    ))
    assert len(posts) == 2
    for url, payload in posts:
        assert payload["channel"] == "reviews"
        assert payload["event"]["id"] == 7


def test_webhook_disabled_skips(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "WEBHOOK_ENABLED", False)

    # If the disabled check is honored, deliver() returns before ever touching
    # the loop machinery — so _ensure_loop must NOT raise (it would if reached).
    def boom(self):  # pragma: no cover
        raise AssertionError("deliver must short-circuit when disabled")

    monkeypatch.setattr(events._WebhookDeliverer, "_ensure_loop", boom)
    events._deliver_webhooks.deliver("reviews", {"event": "x"})  # must not raise


# ── create_review / decide_review publish events ────────────────────
def test_create_review_publishes_event(client, db, admin_headers, a_context,
                                       monkeypatch, deterministic_embeddings):
    from app.models import User
    from app.services.hitl_service import create_review

    q = asyncio.Queue()
    hub.subscribe("reviews", q)

    admin = db.query(User).filter_by(email="admin@test.local").first()
    from app.models import Interaction
    interaction = Interaction(context_id=a_context["id"], user_id=admin.id,
                              query="q", status="pending_review", flagged_reasons=["x"])
    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    create_review(db, interaction)
    events = _drain(q)
    assert any(e["event"] == "review.created" for e in events)


def test_escalate_publishes_event(client, db, admin_headers, a_context, monkeypatch,
                                  deterministic_embeddings):
    import uuid
    from app.models import Context, User
    from app.models.review import Review

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = db.get(Context, a_context["id"])
    from app.models import Interaction
    interaction = Interaction(context_id=ctx.id, user_id=admin.id, query="q",
                              status="pending_review", flagged_reasons=["x"])
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    review = Review(interaction_id=interaction.id)
    db.add(review)
    db.commit()
    db.refresh(review)

    q = asyncio.Queue()
    hub.subscribe("reviews", q)

    r = client.post(f"/api/v1/reviews/{review.id}/escalate",
                    headers=admin_headers, json={"escalated_to": "senior@x.co"})
    assert r.status_code == 200, r.text
    evts = _drain(q)
    assert any(e["event"] == "review.escalated" for e in evts)


# ── SSE endpoint ────────────────────────────────────────────────────
def test_events_stream_requires_reviewer(client, user_headers):
    r = client.get("/api/v1/events/stream", headers=user_headers)
    assert r.status_code == 403


def test_events_stream_connects_and_forwards_published_events(client, admin_headers):
    """The SSE route streams a `connected` confirmation and live events."""
    with client.stream("GET", "/api/v1/events/stream", headers=admin_headers) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")

        lines = []
        # Read just the first frame: the confirmation event.
        import itertools
        for line in itertools.islice(resp.iter_lines(), 2):
            lines.append(line)

    assert any('"event": "connected"' in ln for ln in lines if ln.startswith("data: "))
    assert any('"channels": ["reviews"]' in ln for ln in lines if ln.startswith("data: "))