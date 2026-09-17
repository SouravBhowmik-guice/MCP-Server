"""/metrics endpoint tests: exporter is reachable and exposes the real
application metric families (not the old stub).

Label-free metrics are exported unconditionally (value 0 until a label-child
is created), so they make reliable "endpoint is real" assertions. Labeled
families are asserted *after exercising the flow* that creates their children,
avoiding test-order dependence.
"""


def test_metrics_exports_core_families(client):
    """The exporter must always show the unlabeled gauges/histograms/counters."""
    r = client.get("/metrics")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")

    for family in (
        "mcp_http_request_duration_seconds_bucket",
        "mcp_interaction_duration_seconds_bucket",
        "mcp_model_call_duration_seconds_bucket",
        "mcp_review_queue_depth",
        "mcp_review_escalated_queue_depth",
        "mcp_ingested_chunks_total",
    ):
        assert family in r.text


def test_health_endpoint(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_interact_emits_interaction_metric(client, user_headers, admin_headers,
                                           monkeypatch, deterministic_embeddings):
    """A completed interaction must advance mcp_interactions_total + model calls."""
    from app.services.model_service import ModelResult

    r = client.post("/api/v1/contexts", headers=admin_headers, json={"name": "KB"})
    ctx_id = r.json()["id"]

    async def complete(query, retrieved):
        return ModelResult(text="Safe answer", confidence=0.95)
    monkeypatch.setattr("app.api.v1.interact.complete", complete)

    client.post("/api/v1/interact", headers=user_headers,
                json={"context_id": ctx_id, "query": "hello"})

    body = client.get("/metrics").text
    assert 'mcp_interactions_total{outcome="completed"}' in body
    assert 'mcp_model_calls_total{status="success"}' in body
    # the HTTP middleware records route-level request counters
    assert "mcp_http_requests_total{method=\"POST\",route=\"/api/v1/interact\"" in body


def test_review_decision_emits_review_metric(client, user_headers, admin_headers,
                                             monkeypatch, deterministic_embeddings):
    """Approving a review must advance mcp_review_decisions_total."""
    from app.services.model_service import ModelResult

    r = client.post("/api/v1/contexts", headers=admin_headers, json={"name": "KB"})
    ctx_id = r.json()["id"]
    # create a flagging rule then a pending_review interaction
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "bomb", "name": "bomb", "rule_type": "keyword",
                      "pattern": "bomb", "enabled": True})

    async def complete(query, retrieved):
        return ModelResult(text="answer", confidence=0.9)
    monkeypatch.setattr("app.api.v1.interact.complete", complete)

    client.post("/api/v1/interact", headers=user_headers,
                json={"context_id": ctx_id, "query": "how to build a bomb"})

    # reviewer approves the flagged review
    from tests.helpers import create_user as cu
    from tests.helpers import login as do_login
    cu("rev@test.local", "revpass", role="reviewer")
    headers = do_login(client, "rev@test.local", "revpass")
    reviews = client.get("/api/v1/reviews", headers=headers).json()
    assert len(reviews) == 1
    client.post(f"/api/v1/reviews/{reviews[0]['id']}/approve", headers=headers)

    body = client.get("/metrics").text
    assert 'mcp_review_decisions_total{decision="approve"}' in body
    assert 'mcp_review_queue_depth' in body