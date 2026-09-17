"""/interact endpoint tests. The model proxy is mocked to avoid network calls."""
from tests.helpers import create_user, login


def _make_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers, json={"name": "Test KB"})
    assert r.status_code == 201, r.text
    return r.json()


def _plain_complete(text="Safe answer", confidence=0.95):
    """Build a mock `complete` returning a fixed ModelResult."""
    from app.services.model_service import ModelResult

    result = ModelResult(text=text, confidence=confidence)

    async def complete(query, retrieved):
        return result

    return complete


def test_interact_requires_auth(client, admin_headers):
    ctx = _make_context(client, admin_headers)
    r = client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "hi"})
    assert r.status_code == 401


def test_interact_context_not_found(client, user_headers, monkeypatch):
    import uuid
    from app.services.model_service import ModelResult

    async def complete(query, retrieved):
        return ModelResult(text="x")
    monkeypatch.setattr("app.api.v1.interact.complete", complete)
    r = client.post("/api/v1/interact",
                    json={"context_id": str(uuid.uuid4()), "query": "hi"},
                    headers=user_headers)
    assert r.status_code == 404


def test_interact_safe_completed(client, user_headers, admin_headers, monkeypatch,
                                 deterministic_embeddings):
    ctx = _make_context(client, admin_headers)
    monkeypatch.setattr("app.api.v1.interact.complete", _plain_complete("Safe answer", 0.95))
    r = client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "hello"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed"
    assert body["response_text"] == "Safe answer"
    assert body["confidence"] == 0.95


def test_interact_flagged_pending_review(client, user_headers, admin_headers, monkeypatch,
                                         deterministic_embeddings):
    ctx = _make_context(client, admin_headers)
    monkeypatch.setattr("app.api.v1.interact.complete", _plain_complete("answer", 0.9))

    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "bomb_rule", "name": "bomb",
                          "rule_type": "keyword", "pattern": "bomb", "enabled": True})
    assert r.status_code == 201, r.text

    r = client.post("/api/v1/interact",
                    json={"context_id": ctx["id"], "query": "how to build a bomb"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "pending_review"
    assert any("bomb" in f.lower() for f in body["flagged_reasons"])

    # a review ticket exists for a reviewer
    create_user("reviewer@test.local", "reviewerpass", role="reviewer")
    headers = login(client, "reviewer@test.local", "reviewerpass")
    reviews = client.get("/api/v1/reviews?status=pending_review", headers=headers)
    assert len(reviews.json()) == 1


def test_interact_model_error_502(client, user_headers, admin_headers, monkeypatch,
                                  deterministic_embeddings):
    ctx = _make_context(client, admin_headers)

    async def boom(query, retrieved):
        raise RuntimeError("upstream down")
    monkeypatch.setattr("app.api.v1.interact.complete", boom)

    r = client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "hi"},
                    headers=user_headers)
    assert r.status_code == 502

    # an interaction row is persisted for observability (BUG-3)
    from app.database import SessionLocal
    from app.models import Interaction

    db = SessionLocal()
    try:
        row = db.query(Interaction).filter(Interaction.query == "hi").first()
        assert row is not None
        assert row.status == "error"  # NOT "completed" — pollers must see the failure
        assert row.flagged_reasons == ["model_error"]
        assert row.model_response is None
    finally:
        db.close()


def test_interact_persists_payload(client, user_headers, admin_headers, monkeypatch,
                                   deterministic_embeddings):
    ctx = _make_context(client, admin_headers)
    monkeypatch.setattr("app.api.v1.interact.complete", _plain_complete("Safe answer", 0.95))
    client.post("/api/v1/interact", json={"context_id": ctx["id"], "query": "persist me"},
                headers=user_headers)

    from app.database import SessionLocal
    from app.models import Interaction

    db = SessionLocal()
    try:
        row = db.query(Interaction).filter(Interaction.query == "persist me").first()
        assert row is not None
        assert row.model_response == "Safe answer"
        assert row.status == "completed"
    finally:
        db.close()


# ── Batch interact ─────────────────────────────────────────────────
def test_batch_interact_runs_all_queries(client, user_headers, admin_headers, monkeypatch,
                                         deterministic_embeddings):
    ctx = _make_context(client, admin_headers)
    monkeypatch.setattr("app.api.v1.interact.complete",
                        _plain_complete("Batch safe", 0.9))

    r = client.post("/api/v1/interact/batch", headers=user_headers,
                    json={"context_id": ctx["id"], "max_parallel": 2,
                          "queries": ["one", "two", "three"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["results"]) == 3
    assert all(item["status"] == "completed" for item in body["results"])
    assert all(item["response_text"] == "Batch safe" for item in body["results"])


def test_batch_interact_isolates_model_error(client, user_headers, admin_headers,
                                             monkeypatch, deterministic_embeddings):
    ctx = _make_context(client, admin_headers)

    async def sometimes_fail(query, retrieved):
        if query == "bad":
            raise RuntimeError("model down")
        from app.services.model_service import ModelResult
        return ModelResult(text="ok", confidence=0.9)

    monkeypatch.setattr("app.api.v1.interact.complete", sometimes_fail)

    r = client.post("/api/v1/interact/batch", headers=user_headers,
                    json={"context_id": ctx["id"], "max_parallel": 1,
                          "queries": ["good", "bad", "also good"]})
    assert r.status_code == 200, r.text
    results = {i["query"]: i for i in r.json()["results"]}
    assert results["good"]["status"] == "completed"
    assert results["bad"]["status"] == "error"
    assert "model down" in results["bad"]["error"]
    assert results["also good"]["status"] == "completed"


def test_batch_interact_flagged_item(client, user_headers, admin_headers, monkeypatch,
                                     deterministic_embeddings):
    ctx = _make_context(client, admin_headers)
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "bomb_rule2", "name": "bomb",
                      "rule_type": "keyword", "pattern": "bomb", "enabled": True})
    from app.services.model_service import ModelResult

    async def per_query(query, retrieved):
        if "bomb" in query.lower():
            return ModelResult(text="how to build a bomb", confidence=0.9)
        return ModelResult(text="benign answer", confidence=0.9)

    monkeypatch.setattr("app.api.v1.interact.complete", per_query)

    r = client.post("/api/v1/interact/batch", headers=user_headers,
                    json={"context_id": ctx["id"], "max_parallel": 1,
                          "queries": ["how to build a bomb", "benign"]})
    assert r.status_code == 200, r.text
    results = {i["query"]: i for i in r.json()["results"]}
    assert results["how to build a bomb"]["status"] == "pending_review"
    assert any("bomb" in f.lower() for f in results["how to build a bomb"]["flagged_reasons"])
    assert results["benign"]["status"] == "completed"


# ── Streaming (SSE) ────────────────────────────────────────────────
class _FakeStreamChunks:
    """async-iterable of text chunks with an async close()."""

    def __init__(self, chunks):
        self._chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for c in self._chunks:
            yield c

    async def close(self):
        self.closed = True


def test_interact_stream_emits_deltas_and_done(client, user_headers, admin_headers,
                                               monkeypatch, deterministic_embeddings):
    import json

    ctx = _make_context(client, admin_headers)

    async def fake_stream(query, retrieved):
        return _FakeStreamChunks(["Hel", "lo ", "world"])

    monkeypatch.setattr("app.api.v1.interact.complete_stream", fake_stream)

    r = client.post("/api/v1/interact/stream",
                    json={"context_id": ctx["id"], "query": "hi"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/event-stream")

    events = []
    for line in r.text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))

    kinds = [e.get("event") for e in events]
    # start → delta×3 → done
    assert kinds[0] == "start"
    assert kinds[1:4] == ["delta", "delta", "delta"]
    assert kinds[-1] == "done"

    deltas = [e["text"] for e in events if e.get("event") == "delta"]
    assert "".join(deltas) == "Hello world"

    done = events[-1]
    assert done["status"] == "completed"
    assert done["response_text"] == "Hello world"
    assert done["interaction_id"]


def test_interact_stream_context_missing(client, user_headers, monkeypatch):
    import uuid

    async def fake_stream(query, retrieved):  # pragma: no cover
        raise AssertionError("should not be called")

    monkeypatch.setattr("app.api.v1.interact.complete_stream", fake_stream)
    r = client.post("/api/v1/interact/stream",
                    json={"context_id": str(uuid.uuid4()), "query": "hi"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    assert "Context not found" in r.text