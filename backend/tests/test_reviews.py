"""HITL review workflow tests: queue, decisions, escalation, result polling."""
import uuid

from tests.helpers import create_user, login


def _seed_pending_review(db, *, query="What is 2+2?", response="4", flags=None, user_id=None, ctx_id=None):
    from app.models import Context, Interaction, Review, User

    owner = db.query(User).filter(User.email == "user@test.local").first()
    if user_id is None:
        user_id = owner.id
    ctx = db.query(Context).first()
    if ctx_id is None:
        ctx_id = ctx.id
    interaction = Interaction(
        context_id=ctx_id, user_id=user_id, query=query,
        model_response=response, status="pending_review",
        flagged_reasons=flags or ["Random QA sample"], confidence=0.5,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    review = Review(interaction_id=interaction.id)
    db.add(review)
    db.commit()
    db.refresh(review)
    return review, interaction


def test_review_queue_only_for_reviewers(client, admin_headers, user_headers, db, deterministic_embeddings):
    # plain user cannot list
    assert client.get("/api/v1/reviews", headers=user_headers).status_code == 403
    # admin/reviewer can
    assert client.get("/api/v1/reviews", headers=admin_headers).status_code == 200


def test_review_approve_flow(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)

    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, interaction = _seed_pending_review(db, user_id=user.id, ctx_id=ctx.id)

    # approve with notes
    r = client.post(f"/api/v1/reviews/{review.id}/approve", headers=admin_headers,
                    json={"notes": "looks good"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["decision"] == "approve"
    assert body["status"] == "approved"
    assert body["reviewed_by"] == "admin@test.local"

    # duplicate decision rejected
    r2 = client.post(f"/api/v1/reviews/{review.id}/approve", headers=admin_headers)
    assert r2.status_code == 409

    # result polling returns released response to the owner
    owner_headers = login(client, "user@test.local", "userpass")
    res = client.get(f"/api/v1/interactions/{interaction.id}/result", headers=owner_headers)
    assert res.status_code == 200
    assert res.json()["ready"] is True
    assert res.json()["response_text"] == "4"


def test_review_reject_replaces_response(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB2", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, interaction = _seed_pending_review(db, response="bad answer", user_id=user.id, ctx_id=ctx.id)

    r = client.post(f"/api/v1/reviews/{review.id}/reject", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"

    res = client.get(f"/api/v1/interactions/{interaction.id}/result",
                     headers=login(client, "user@test.local", "userpass")).json()
    assert res["response_text"] == "I cannot answer that question."


def test_review_edit_text(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB3", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, interaction = _seed_pending_review(db, response="original", user_id=user.id, ctx_id=ctx.id)

    r = client.post(f"/api/v1/reviews/{review.id}/edit", headers=admin_headers,
                    json={"edited_response": "corrected", "notes": "fixed"})
    assert r.status_code == 200
    assert r.json()["edited_response"] == "corrected"
    assert r.json()["status"] == "edited"

    res = client.get(f"/api/v1/interactions/{interaction.id}/result",
                     headers=login(client, "user@test.local", "userpass")).json()
    assert res["response_text"] == "corrected"


def test_review_detail_and_audit(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB4", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, _ = _seed_pending_review(db, user_id=user.id, ctx_id=ctx.id)

    r = client.get(f"/api/v1/reviews/{review.id}", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["query"] == "What is 2+2?"

    # view is audited
    audit = client.get("/api/v1/admin/audit", headers=admin_headers)
    actions = [a["action"] for a in audit.json()]
    assert "review.view" in actions


def test_escalation_surfaces_first(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB5", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()

    r1, _ = _seed_pending_review(db, query="q1", user_id=user.id, ctx_id=ctx.id)

    # second review gets escalated
    r2, _ = _seed_pending_review(db, query="q2", user_id=user.id, ctx_id=ctx.id)
    esc = client.post(f"/api/v1/reviews/{r2.id}/escalate", headers=admin_headers,
                      json={"note": "uncertain", "escalated_to": "legal@test.local"})
    assert esc.status_code == 200, esc.text
    assert esc.json()["escalated"] is True

    queue = client.get("/api/v1/reviews", headers=admin_headers).json()
    assert queue[0]["id"] == str(r2.id)  # escalated first
    assert queue[0]["escalation_note"] == "uncertain"

    # escalation can still be decided
    r = client.post(f"/api/v1/reviews/{r2.id}/approve", headers=admin_headers)
    assert r.status_code == 200


def test_result_polling_while_pending(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB6", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, interaction = _seed_pending_review(db, user_id=user.id, ctx_id=ctx.id)

    res = client.get(f"/api/v1/interactions/{interaction.id}/result",
                     headers=login(client, "user@test.local", "userpass"))
    assert res.json()["ready"] is False
    assert "under human review" in res.json()["message"]


def test_result_access_denied(client, admin_headers, db, deterministic_embeddings):
    from app.models import Context, User

    admin = db.query(User).filter(User.email == "admin@test.local").first()
    ctx = Context(name="KB7", owner_id=admin.id)
    db.add(ctx)
    db.commit()
    db.refresh(ctx)
    create_user("user@test.local", "userpass")
    create_user("other@test.local", "pw")
    user = db.query(User).filter(User.email == "user@test.local").first()
    review, interaction = _seed_pending_review(db, user_id=user.id, ctx_id=ctx.id)

    # another plain user cannot poll someone else's interaction
    other = login(client, "other@test.local", "pw")
    r = client.get(f"/api/v1/interactions/{interaction.id}/result", headers=other)
    assert r.status_code == 403


def test_review_not_found(client, admin_headers):
    r = client.post(f"/api/v1/reviews/{uuid.uuid4()}/approve", headers=admin_headers)
    assert r.status_code == 404