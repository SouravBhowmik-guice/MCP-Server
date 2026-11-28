"""Safety rules API tests — admin CRUD for HITL rule configuration."""
from tests.helpers import create_user, login


def _make_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers, json={"name": "Test KB"})
    assert r.status_code == 201, r.text
    return r.json()


# ── Admin: Safety Rule CRUD ─────────────────────────────────────────
def test_create_safety_rule_keyword(client, admin_headers):
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "test_keyword_rule", "name": "Test keyword", "rule_type": "keyword",
                          "pattern": "badword", "enabled": True})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "Test keyword"
    assert body["rule_type"] == "keyword"
    assert body["pattern"] == "badword"
    assert body["enabled"] is True


def test_create_safety_rule_confidence(client, admin_headers):
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "test_confidence_rule", "name": "Low confidence", "rule_type": "confidence",
                          "threshold": 0.3, "enabled": True})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["rule_type"] == "confidence"
    assert body["threshold"] == 0.3


def test_create_safety_rule_random(client, admin_headers):
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "test_random_rule", "name": "Random QA", "rule_type": "random",
                          "threshold": 0.1, "enabled": True})
    assert r.status_code == 201, r.text
    assert r.json()["rule_type"] == "random"


def test_create_safety_rule_harm(client, admin_headers):
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "test_harm_rule", "name": "Harm detection", "rule_type": "harm",
                          "enabled": True})
    assert r.status_code == 201, r.text
    assert r.json()["rule_type"] == "harm"


def test_list_safety_rules(client, admin_headers):
    # Create a few rules
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "rule_one", "name": "Rule one", "rule_type": "keyword",
                      "pattern": "test", "enabled": True})
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "rule_two", "name": "Rule two", "rule_type": "confidence",
                      "threshold": 0.5, "enabled": False})

    r = client.get("/api/v1/admin/safety-rules", headers=admin_headers)
    assert r.status_code == 200, r.text
    rules = r.json()
    assert len(rules) >= 2
    names = [rule["name"] for rule in rules]
    assert "Rule one" in names
    assert "Rule two" in names


def test_update_safety_rule(client, admin_headers):
    # Create
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "update_test_rule", "name": "Original", "rule_type": "keyword",
                          "pattern": "bad", "enabled": True})
    rule_id = r.json()["id"]

    # Update
    r = client.patch(f"/api/v1/admin/safety-rules/{rule_id}", headers=admin_headers,
                     json={"name": "Updated", "pattern": "worse", "enabled": False})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "Updated"
    assert body["pattern"] == "worse"
    assert body["enabled"] is False


def test_delete_safety_rule(client, admin_headers):
    # Create
    r = client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                    json={"id": "delete_test_rule", "name": "To delete", "rule_type": "keyword",
                          "pattern": "test", "enabled": True})
    rule_id = r.json()["id"]

    # Delete
    r = client.delete(f"/api/v1/admin/safety-rules/{rule_id}", headers=admin_headers)
    assert r.status_code == 204, r.text

    # Verify gone
    r = client.get("/api/v1/admin/safety-rules", headers=admin_headers)
    ids = [rule["id"] for rule in r.json()]
    assert rule_id not in ids


# ── Role restrictions ────────────────────────────────────────────────
def test_safety_rules_requires_admin(client, user_headers, reviewer_headers):
    # Regular user cannot create
    r = client.post("/api/v1/admin/safety-rules", headers=user_headers,
                    json={"id": "forbidden_rule", "name": "Test", "rule_type": "keyword", "pattern": "x"})
    assert r.status_code == 403

    # Reviewer cannot create
    r = client.post("/api/v1/admin/safety-rules", headers=reviewer_headers,
                    json={"id": "forbidden_rule2", "name": "Test", "rule_type": "keyword", "pattern": "x"})
    assert r.status_code == 403


# ── Rule enforcement in HITL ────────────────────────────────────────
def test_keyword_rule_triggers_flag(client, user_headers, admin_headers,
                                    monkeypatch, deterministic_embeddings):
    from app.services.model_service import ModelResult

    async def complete(query, retrieved):
        return ModelResult(text="response", confidence=0.9)

    monkeypatch.setattr("app.api.v1.interact.complete", complete)

    ctx = _make_context(client, admin_headers)

    # Create a keyword rule
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "flag_secret_rule", "name": "Flag secret", "rule_type": "keyword",
                      "pattern": "secret", "enabled": True})

    # Query containing the keyword triggers flag
    r = client.post("/api/v1/interact",
                    json={"context_id": ctx["id"], "query": "tell me the secret"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "pending_review"
    assert any("secret" in f.lower() for f in body["flagged_reasons"])


def test_disabled_rule_does_not_trigger(client, user_headers, admin_headers,
                                        monkeypatch, deterministic_embeddings):
    from app.services.model_service import ModelResult

    async def complete(query, retrieved):
        return ModelResult(text="response", confidence=0.9)

    monkeypatch.setattr("app.api.v1.interact.complete", complete)

    ctx = _make_context(client, admin_headers)

    # Create a disabled keyword rule
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "disabled_secret_rule", "name": "Disabled rule", "rule_type": "keyword",
                      "pattern": "secret", "enabled": False})

    # Query should NOT trigger flag
    r = client.post("/api/v1/interact",
                    json={"context_id": ctx["id"], "query": "tell me the secret"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "completed"


def test_confidence_rule_triggers_below_threshold(client, user_headers, admin_headers,
                                                   monkeypatch, deterministic_embeddings):
    ctx = _make_context(client, admin_headers)

    # Set a high confidence threshold
    client.post("/api/v1/admin/safety-rules", headers=admin_headers,
                json={"id": "strict_confidence_rule", "name": "Strict confidence", "rule_type": "confidence",
                      "threshold": 0.95, "enabled": True})

    # Return low confidence response
    from app.services.model_service import ModelResult

    async def complete(query, retrieved):
        return ModelResult(text="unsure answer", confidence=0.5)

    monkeypatch.setattr("app.api.v1.interact.complete", complete)

    r = client.post("/api/v1/interact",
                    json={"context_id": ctx["id"], "query": "what is 2+2"},
                    headers=user_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "pending_review"
    assert any("confidence" in f.lower() for f in body["flagged_reasons"])