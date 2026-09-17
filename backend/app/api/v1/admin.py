from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_user_factory
from ...database import get_db
from ...models import AuditLog, Context, ContextDocument, Interaction, SafetyRule, User
from ...schemas.admin import SafetyRuleCreate, SafetyRuleOut, SafetyRuleUpdate, StatsOut
from ...schemas.auth import UserOut
from ...services.audit import log_action
from ...services.maintenance import purge_old_records, purge_orphaned_collections, reindex_chroma
from ..deps import require_roles

# Admin endpoints are authenticated, so the shared reverse-proxy IP is not a
# fair scope — give each admin account a per-user budget instead.
_admin_rate_limit = Depends(rate_limit_user_factory(settings.ADMIN_RATE_LIMIT_PER_MINUTE, "admin"))

router = APIRouter(
        prefix="/admin", tags=["admin"],
        dependencies=[Depends(require_roles("admin")), _admin_rate_limit],
)


# ── Users ────────────────────────────────────────────────────────────
@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
        return [UserOut.model_validate(u) for u in db.query(User).order_by(User.created_at.desc()).all()]


@router.patch("/users/{user_id}/role")
def set_role(
        user_id: UUID,
        role: str = Query(...),
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        if role not in {"admin", "reviewer", "user"}:
                raise HTTPException(status_code=422, detail="Invalid role")
        user = db.get(User, user_id)
        if user is None:
                raise HTTPException(status_code=404, detail="User not found")
        user.role = role
        db.commit()
        db.refresh(user)
        log_action(db, admin, "admin.set_role", "user", user_id, {"role": role})
        return UserOut.model_validate(user)


# ── Safety rules ─────────────────────────────────────────────────────
@router.get("/safety-rules", response_model=list[SafetyRuleOut])
def list_rules(db: Session = Depends(get_db)):
        return [SafetyRuleOut.model_validate(r) for r in db.query(SafetyRule).all()]


@router.post("/safety-rules", response_model=SafetyRuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(
        payload: SafetyRuleCreate,
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        if db.get(SafetyRule, payload.id):
                raise HTTPException(status_code=409, detail="Rule id already exists")
        rule = SafetyRule(**payload.model_dump())
        db.add(rule)
        db.commit()
        db.refresh(rule)
        log_action(db, admin, "safety_rule.create", "safety_rule", rule.id)
        return SafetyRuleOut.model_validate(rule)


@router.patch("/safety-rules/{rule_id}", response_model=SafetyRuleOut)
def update_rule(
        rule_id: str,
        payload: SafetyRuleUpdate,
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        rule = db.get(SafetyRule, rule_id)
        if rule is None:
                raise HTTPException(status_code=404, detail="Rule not found")
        for field, value in payload.model_dump(exclude_unset=True).items():
                setattr(rule, field, value)
        db.commit()
        db.refresh(rule)
        log_action(db, admin, "safety_rule.update", "safety_rule", rule.id)
        return SafetyRuleOut.model_validate(rule)


@router.delete("/safety-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
        rule_id: str,
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        rule = db.get(SafetyRule, rule_id)
        if rule is None:
                raise HTTPException(status_code=404, detail="Rule not found")
        db.delete(rule)
        db.commit()
        log_action(db, admin, "safety_rule.delete", "safety_rule", rule_id)


# ── Audit trail (admin sees all) ─────────────────────────────────────
@router.get("/audit")
def get_audit(
        skip: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=500),
        db: Session = Depends(get_db),
):
        rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit).all()
        return [
                {
                        "id": str(r.id), "actor": r.actor_email, "role": r.actor_role,
                        "action": r.action, "target_type": r.target_type,
                        "target_id": r.target_id, "details": r.details,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
        ]


# ── Stats ────────────────────────────────────────────────────────────
@router.get("/stats", response_model=StatsOut)
def get_stats(db: Session = Depends(get_db)):
        total = db.query(Interaction).count()
        pending = db.query(Interaction).filter(Interaction.status == "pending_review").count()
        approved = db.query(Interaction).filter(Interaction.status == "approved").count()
        rejected = db.query(Interaction).filter(Interaction.status == "rejected").count()
        edited = db.query(Interaction).filter(Interaction.status == "edited").count()
        completed = db.query(Interaction).filter(Interaction.status == "completed").count()
        contexts = db.query(Context).count()
        docs = db.query(ContextDocument).count()

        # Flag breakdown across pending reviews
        breakdown: dict[str, int] = {}
        for row in db.query(Interaction.flagged_reasons).filter(
                Interaction.flagged_reasons.isnot(None)
        ):
                reasons = row[0] or []
                for reason in reasons:
                        key = str(reason).split(":")[0].strip()
                        breakdown[key] = breakdown.get(key, 0) + 1

        return StatsOut(
                total_interactions=total,
                pending_reviews=pending,
                approved=approved,
                rejected=rejected,
                edited=edited,
                completed=completed,
                total_contexts=contexts,
                total_documents=docs,
                flag_breakdown=breakdown,
        )


# ── Retention / maintenance ──────────────────────────────────────────
@router.post("/purge")
def run_purge(
        older_than_days: Optional[int] = Query(None, ge=1),
        include_pending: bool = Query(False),
        dry_run: bool = Query(False),
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        """Age-based retention: delete interactions + audit logs past the cutoff.

        Add `dry_run=true` to preview counts without deleting. Pending reviews
        are skipped by default so an in-flight decision survives the purge.
        """
        summary = purge_old_records(
                db,
                older_than_days=older_than_days,
                include_pending=include_pending,
                dry_run=dry_run,
        )
        if not dry_run:
                log_action(db, admin, "admin.purge", "system", None, summary)
        return summary


@router.post("/maintenance/reindex-chroma")
def run_reindex(
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        """Rebuild all Chroma collections from stored documents (FRAG-4 path)."""
        result = reindex_chroma(db)
        log_action(db, admin, "admin.reindex_chroma", "system", None, result)
        return result


@router.post("/maintenance/purge-orphan-collections")
def run_orphan_purge(
        admin: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
):
        """Drop Chroma collections whose context no longer exists in the DB."""
        dropped = purge_orphaned_collections()
        log_action(db, admin, "admin.purge_orphans", "system", None, {"dropped": dropped})
        return {"collections_dropped": dropped}