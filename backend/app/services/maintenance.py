"""Operational maintenance: retention purging and Chroma reindexing.

- purge_old_records(): age-based retention for interactions (reviews cascade)
  and audit logs. Pending reviews are excluded by default so an in-flight
  safety decision is never silently destroyed by a scheduled purge.
- purge_orphaned_collections(): drop Chroma collections whose context no
  longer exists in the relational DB — the vector-side retention that keeps a
  deleted context's embeddings from leaking forever.
- reindex_chroma(): rebuild Chroma from the relational documents table — the
  recovery path after a vector-store format upgrade (FRAG-4) or corruption.
"""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AuditLog, Context, ContextDocument, Interaction
from . import context_engine

logger = logging.getLogger(__name__)


def _now():
        return datetime.now(timezone.utc)


def purge_old_records(
        db: Session,
        older_than_days: int | None = None,
        include_pending: bool = False,
        dry_run: bool = False,
) -> dict:
        """Delete aged-out interaction/audit rows. Returns a summary.

        NOTE: Chroma vectors are NOT removed per interaction — embeddings belong
        to contexts/documents, so purging an interaction must keep search data
        intact for the context's remaining documents. Vector cleanup for deleted
        contexts is handled by purge_orphaned_collections().
        """
        days = older_than_days or settings.RETENTION_DAYS
        cutoff = _now() - timedelta(days=days)

        interactions_q = db.query(Interaction).filter(Interaction.created_at < cutoff)
        if not include_pending:
                interactions_q = interactions_q.filter(Interaction.status != "pending_review")
        interactions = interactions_q.count()

        audit_q = db.query(AuditLog).filter(AuditLog.created_at < cutoff)
        audit_logs = audit_q.count()

        if dry_run:
                return {
                        "older_than_days": days,
                        "cutoff": cutoff.isoformat(),
                        "interactions": interactions,
                        "audit_logs": audit_logs,
                        "dry_run": True,
                }

        interactions_q.delete(synchronize_session=False)
        audit_q.delete(synchronize_session=False)
        db.commit()

        return {
                "older_than_days": days,
                "cutoff": cutoff.isoformat(),
                "interactions": interactions,
                "audit_logs": audit_logs,
                "dry_run": False,
        }


def purge_orphaned_collections() -> int:
        """Delete Chroma collections whose context row no longer exists.

        Returns the number of collections dropped. Also evicted from the in-
        process cache so a re-created context starts clean.
        """
        from ..database import SessionLocal

        db = SessionLocal()
        dropped = 0
        try:
                client = context_engine._get_chroma()
                existing = {str(ctx.id).replace("-", "_") for ctx in db.query(Context.id).all()}
                with context_engine._cache_lock:
                        for name in list(context_engine._collection_cache):
                                if name not in existing:
                                        context_engine._collection_cache.pop(name, None)
                        for coll in client.list_collections():
                                name = coll.name
                                if name.startswith("ctx_") and name not in existing:
                                        try:
                                                client.delete_collection(name)
                                                dropped += 1
                                        except Exception as exc:  # pragma: no cover
                                                logger.warning("Failed to drop collection %s: %s", name, exc)
        finally:
                db.close()
        return dropped


def reindex_chroma_for_context(db: Session, context_id) -> int:
        """Rebuild one context's Chroma collection from document rows."""
        ctx = db.get(Context, context_id)
        if ctx is None:
                return 0
        context_engine.delete_context_vectors(context_id)
        docs = db.query(ContextDocument).filter(
                ContextDocument.context_id == context_id
        ).order_by(ContextDocument.chunk_index).all()
        count = 0
        for d in docs:
                context_engine.add_document(
                        db, ctx, d.content, source=d.source or None, redact=False
                )
                count += 1
        return count


def reindex_chroma(db: Session) -> dict:
        """Rebuild ALL Chroma collections from the relational documents table."""
        contexts = db.query(Context).all()
        total = 0
        for ctx in contexts:
                total += reindex_chroma_for_context(db, ctx.id)
        return {"reindexed_contexts": len(contexts), "documents_added": total}


# ── async scheduler hook ─────────────────────────────────────────────
async def run_scheduled_purge() -> None:
        """One-shot purge executed at startup when PURGE_ENABLED is set."""
        from ..database import SessionLocal

        if not settings.PURGE_ENABLED:
                return
        db = SessionLocal()
        try:
                summary = purge_old_records(db)
                orphans = purge_orphaned_collections()
                logger.info(
                        "Scheduled purge complete: %s, orphaned collections dropped: %s",
                        summary, orphans,
                )
        finally:
                db.close()