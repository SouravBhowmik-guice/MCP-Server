"""Background ingestion worker.

File uploads are chunked + embedded off the HTTP request path. The endpoint
persists an IngestionJob row and hands the work to a bounded thread pool; the
client polls the job for status. Only the model embedding/chunking (CPU +
I/O heavy) runs on the worker — DB writes use their own short-lived session so
nothing touches the request session across threads.
"""
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from ..config import settings
from ..database import SessionLocal
from ..models import IngestionJob, Context
from ..services import context_engine
from ..services.metrics import CONTEXT_CHUNKS, INGESTED_CHUNKS

logger = logging.getLogger(__name__)

# Bounded global worker pool (kept small — embedding is CPU/IO bound).
_pool: ThreadPoolExecutor | None = None


def _utcnow() -> datetime:
        return datetime.now(timezone.utc)


def get_pool() -> ThreadPoolExecutor:
        global _pool
        if _pool is None:
                _pool = ThreadPoolExecutor(
                        max_workers=settings.INGESTION_WORKERS, thread_name_prefix="ingest"
                )
        return _pool


def shutdown_pool() -> None:
        """Gracefully shut the worker pool down (called on app shutdown)."""
        global _pool
        if _pool is not None:
                _pool.shutdown(wait=False)
                _pool = None


def queue_job(context_id, user_id, filename: str, blocks: list[str]) -> uuid.UUID:
        """Persist a queued IngestionJob and submit it to the worker pool.

        Returns the job id so the caller can return immediately.
        """
        db = SessionLocal()
        job_id = uuid.uuid4()
        try:
                job = IngestionJob(
                        id=job_id,
                        context_id=context_id,
                        user_id=user_id,
                        filename=filename,
                        status="queued",
                        blocks=len(blocks),
                )
                db.add(job)
                db.commit()
        finally:
                db.close()
        # Work is processed off the request thread; the job row is the durable
        # record, the blocks live in memory for as long as the process does.
        get_pool().submit(_process_job, job_id, context_id, user_id, filename, blocks)
        return job_id


def _mark(db, job_id, **fields) -> None:
        row = db.get(IngestionJob, job_id)
        if row is not None:
                for k, v in fields.items():
                        setattr(row, k, v)
                db.commit()


def _process_job(job_id, context_id, user_id, filename, blocks) -> None:
        db = SessionLocal()
        try:
                _mark(db, job_id, status="processing")
                ctx = db.get(Context, context_id)
                if ctx is None:
                        _mark(db, job_id, status="failed",
                              error="Context not found", finished_at=_utcnow())
                        return
                total_chunks = 0
                for block in blocks:
                        docs = context_engine.add_document(
                                db, ctx, block, source=filename
                        )
                        total_chunks += len(docs)
                INGESTED_CHUNKS.inc(total_chunks)
                CONTEXT_CHUNKS.labels(context_id=str(context_id)).set(total_chunks)
                _mark(db, job_id, status="completed", chunks_indexed=total_chunks,
                      finished_at=_utcnow())
        except Exception as exc:  # noqa: BLE001 — job must not crash the worker
                logger.exception("Ingestion job %s failed", job_id)
                try:
                        _mark(db, job_id, status="failed", error=str(exc),
                              finished_at=_utcnow())
                except Exception:
                        logger.exception("Failed to record job %s failure", job_id)
        finally:
                db.close()


def mark_interrupted_on_startup() -> int:
        """Reset `processing` jobs left over from a crash/restart to `failed`.

        A `processing` row after startup means the worker never got to finish
        (its in-memory blocks died with the process). Make that visible rather
        than leaving a job queued forever.
        """
        db = SessionLocal()
        try:
                rows = db.query(IngestionJob).filter(
                        IngestionJob.status.in_(["queued", "processing"])
                ).all()
                for row in rows:
                        row.status = "failed"
                        row.error = "Interrupted by server restart; re-upload to retry"
                        row.finished_at = _utcnow()
                db.commit()
                return len(rows)
        finally:
                db.close()