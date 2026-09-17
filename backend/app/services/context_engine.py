"""Context Engine — vector store (ChromaDB) CRUD and semantic search.

Uses an embedded persistent ChromaDB client so no external service is needed.
Each Context session maps 1:1 to a ChromaDB collection.
"""
import logging
import threading
from typing import Optional
import uuid

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Context, ContextDocument
from .embeddings import chunk_text, embed_texts, redact_pii
from . import search_cache

logger = logging.getLogger(__name__)

# Module-level mutable state, guarded by a lock: the module is used from both
# the async event loop and worker threads, so lazy init and collection lookups
# must be serialized to avoid races (FRAG-1).
_collection_cache: dict[str, object] = {}
_cache_lock = threading.RLock()
_chroma = None


def _get_chroma():
        global _chroma
        if _chroma is None:
                import chromadb

                with _cache_lock:
                        if _chroma is None:  # double-checked locking
                                path = settings.CHROMA_DIR
                                try:
                                        _chroma = chromadb.PersistentClient(path=path)
                                except Exception as exc:
                                        # FRAG-4: chromadb was upgraded (0.4.x → 1.5.x); a
                                        # leftover store in the old format won't open. Don't
                                        # brick the app and don't destroy data: quarantine the
                                        # legacy dir and start fresh, then log that a reindex
                                        # from the relational store is required to restore
                                        # search. ContextDocument rows are the source of truth,
                                        # so nothing is permanently lost.
                                        _quarantine_legacy_chroma(path, exc)
                                        _chroma = chromadb.PersistentClient(path=path)
        return _chroma


def _quarantine_legacy_chroma(path: str, exc: Exception) -> None:
        import os
        import shutil
        import time

        if not os.path.isdir(path):
                raise RuntimeError(
                        "Could not open Chroma store at %s (%s) and no directory "
                        "exists to quarantine; fix CHROMA_DIR and retry." % (path, exc)
                ) from exc
        quarantine = f"{path}.legacy.{int(time.time())}"
        try:
                shutil.move(path, quarantine)
        except Exception as move_exc:  # pragma: no cover
                raise RuntimeError(
                        "Could not open Chroma store at %s and could not quarantine it "
                        "(%s). Move/delete it manually, or run the reindex maintenance "
                        "endpoint." % (path, move_exc)
                ) from exc
        logger.warning(
                "Legacy/incompatible Chroma store at %s quarantined to %s. Run "
                "POST /api/v1/admin/maintenance/reindex-chroma to restore search "
                "from stored documents. (original error: %s)",
                path, quarantine, exc,
        )


def _collection_name(context_id) -> str:
        return f"ctx_{str(context_id).replace('-', '_')}"


def _get_collection(context_id, create: bool = True):
        name = _collection_name(context_id)
        with _cache_lock:
                if name in _collection_cache:
                        return _collection_cache[name]
                client = _get_chroma()
                try:
                        coll = client.get_collection(name)
                except Exception:
                        if not create:
                                return None
                        coll = client.create_collection(name)
                _collection_cache[name] = coll
                return coll


# ── Data plane ──────────────────────────────────────────────────────
def add_document(
        db: Session,
        context: Context,
        content: str,
        source: Optional[str] = None,
        redact: bool = True,
) -> list[ContextDocument]:
        """Chunk, embed, store in ChromaDB, and persist doc rows. Returns docs."""
        if redact:
                content = redact_pii(content)
        chunks = chunk_text(content)
        if not chunks:
                return []

        coll = _get_collection(context.id)
        ids = [f"{context.id}_{uuid.uuid4().hex}" for _ in chunks]
        # Chroma metadata needs to be JSON-serializable flat dict
        metadatas = [{"context_id": str(context.id), "source": source or "", "chunk": i}
                     for i in range(len(chunks))]
        embeddings = embed_texts(chunks)
        coll.add(ids=ids, embeddings=embeddings, documents=chunks, metadatas=metadatas)

        docs = []
        for i, chunk in enumerate(chunks):
                doc = ContextDocument(
                        context_id=context.id,
                        content=chunk,
                        source=source,
                        chunk_index=i,
                        embedding_id=ids[i],
                )
                db.add(doc)
                docs.append(doc)
        db.commit()
        for d in docs:
                db.refresh(d)
        # Document set changed — cached search results for this context are stale.
        search_cache.invalidate(context.id)
        return docs


def search(context_id, query: str, top_k: int = 5) -> list[dict]:
        """Semantic search within a context. Returns [{content, source, distance}]."""
        if settings.SEARCH_CACHE_ENABLED:
                cached = search_cache.get(context_id, query, top_k)
                if cached is not None:
                        return cached

        coll = _get_collection(context_id, create=False)
        if coll is None or coll.count() == 0:
                return []
        qvec = embed_texts([query])[0]
        result = coll.query(query_embeddings=[qvec], n_results=min(top_k, coll.count()))
        out = []
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        for content, meta, dist in zip(docs, metas, distances):
                out.append({
                        "content": content,
                        "source": (meta or {}).get("source", ""),
                        "distance": round(float(dist), 4),
                })
        if settings.SEARCH_CACHE_ENABLED:
                search_cache.set(context_id, query, top_k, out)
        return out


def delete_context_vectors(context_id):
        """Remove the Chroma collection backing a context."""
        name = _collection_name(context_id)
        search_cache.invalidate(context_id)
        with _cache_lock:
                _collection_cache.pop(name, None)
                try:
                        _get_chroma().delete_collection(name)
                except Exception:
                        logger.debug("No collection to delete for %s", name)


def context_stats(context_id) -> dict:
        coll = _get_collection(context_id, create=False)
        return {"chunks": coll.count() if coll else 0}