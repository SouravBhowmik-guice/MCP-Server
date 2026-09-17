"""Retention purge + Chroma reindex tests."""
from datetime import datetime, timedelta, timezone

from app.models import AuditLog, Context, Interaction, User
from app.services.maintenance import purge_old_records


def _old_ts(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _new_ts() -> datetime:
    return datetime.now(timezone.utc)


def _make_ctx(db, admin, name):
    ctx = Context(name=name, owner_id=admin.id)
    db.add(ctx)
    db.flush()
    return ctx


def test_purge_deletes_old_interactions_and_audit(client, db, admin_headers):
    # import models (db is a session on the in-memory DB)
    from app.models import Context, User

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = _make_ctx(db, admin, "KB")

    old = Interaction(context_id=ctx.id, user_id=admin.id, query="old q",
                      status="completed", created_at=_old_ts(200))
    fresh = Interaction(context_id=ctx.id, user_id=admin.id, query="fresh q",
                        status="completed", created_at=_new_ts())
    db.add(old)
    db.add(fresh)
    db.flush()
    db.add(AuditLog(user_id=admin.id, actor_email=admin.email,
                    actor_role="admin", action="test.old", created_at=_old_ts(300)))
    db.commit()

    summary = purge_old_records(db, older_than_days=90)
    assert summary["interactions"] == 1
    assert summary["audit_logs"] == 1
    assert db.query(Interaction).filter(Interaction.query == "old q").first() is None
    assert db.query(Interaction).filter(Interaction.query == "fresh q").first() is not None
    assert db.query(AuditLog).filter(AuditLog.action == "test.old").first() is None


def test_purge_skips_pending_reviews(client, db, admin_headers):
    from app.models import Context, User

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = _make_ctx(db, admin, "KB2")

    pending = Interaction(context_id=ctx.id, user_id=admin.id, query="pending q",
                          status="pending_review", created_at=_old_ts(200))
    db.add(pending)
    db.commit()

    summary = purge_old_records(db, older_than_days=90)
    assert summary["interactions"] == 0  # pending kept by default
    assert db.query(Interaction).filter(Interaction.query == "pending q").first() is not None


def test_purge_include_pending(client, db, admin_headers):
    from app.models import Context, User

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = _make_ctx(db, admin, "KB3")

    pending = Interaction(context_id=ctx.id, user_id=admin.id, query="pending q2",
                          status="pending_review", created_at=_old_ts(200))
    db.add(pending)
    db.commit()

    summary = purge_old_records(db, older_than_days=90, include_pending=True)
    assert summary["interactions"] == 1
    assert db.query(Interaction).filter(Interaction.query == "pending q2").first() is None


def test_purge_dry_run_does_not_delete(client, db, admin_headers):
    from app.models import Context, User

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = _make_ctx(db, admin, "KB4")

    old = Interaction(context_id=ctx.id, user_id=admin.id, query="old dry",
                      status="completed", created_at=_old_ts(200))
    db.add(old)
    db.commit()

    summary = purge_old_records(db, older_than_days=90, dry_run=True)
    assert summary["interactions"] == 1
    assert summary["dry_run"] is True
    assert db.query(Interaction).filter(Interaction.query == "old dry").first() is not None


def test_purge_admin_endpoint(client, db, admin_headers):
    from app.models import Context, User

    admin = db.query(User).filter_by(email="admin@test.local").first()
    ctx = _make_ctx(db, admin, "KB5")

    old = Interaction(context_id=ctx.id, user_id=admin.id, query="endpoint old",
                      status="completed", created_at=_old_ts(200))
    db.add(old)
    db.commit()

    # dry-run first
    r = client.post("/api/v1/admin/purge?dry_run=true", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["interactions"] == 1
    assert db.query(Interaction).filter(Interaction.query == "endpoint old").first() is not None

    # then real purge
    r = client.post("/api/v1/admin/purge", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["interactions"] == 1
    assert r.json()["dry_run"] is False
    db.expire_all()
    assert db.query(Interaction).filter(Interaction.query == "endpoint old").first() is None


def test_purge_requires_admin(client, user_headers, admin_headers):
    r = client.post("/api/v1/admin/purge", headers=user_headers)
    assert r.status_code == 403