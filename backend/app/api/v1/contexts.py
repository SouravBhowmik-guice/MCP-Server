import json
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ...config import settings
from ...core.rate_limit import rate_limit_user_factory
from ...database import get_db
from ...models import Context, ContextDocument, User
from ...schemas.context import (
        ContextCreate,
        ContextOut,
        ContextUpdate,
        DocumentCreate,
        DocumentOut,
        SearchResult,
)
from ...services.audit import log_action
from ...services import context_engine
from ..deps import get_current_user, require_roles

_context_rate_limit = Depends(rate_limit_user_factory(settings.RATE_LIMIT_PER_MINUTE, "contexts"))

router = APIRouter(prefix="/contexts", tags=["contexts"], dependencies=[_context_rate_limit])


def _get_context_or_404(db: Session, context_id: UUID) -> Context:
        ctx = db.get(Context, context_id)
        if ctx is None:
                raise HTTPException(status_code=404, detail="Context not found")
        return ctx


def _ctx_out(db: Session, ctx: Context) -> ContextOut:
        docs = db.query(ContextDocument).filter_by(context_id=ctx.id).count()
        stats = context_engine.context_stats(ctx.id)
        return ContextOut(
                id=ctx.id,
                name=ctx.name,
                description=ctx.description,
                owner_id=ctx.owner_id,
                metadata_json=ctx.metadata_json,
                document_count=docs,
                chunk_count=stats["chunks"],
                created_at=ctx.created_at,
                updated_at=ctx.updated_at,
        )


@router.post("", response_model=ContextOut, status_code=status.HTTP_201_CREATED)
def create_context(
        payload: ContextCreate,
        user: User = Depends(require_roles("admin", "reviewer")),
        db: Session = Depends(get_db),
):
        ctx = Context(
                name=payload.name,
                description=payload.description,
                owner_id=user.id,
                metadata_json=json.dumps(payload.metadata_json) if payload.metadata_json else None,
        )
        db.add(ctx)
        db.commit()
        db.refresh(ctx)
        log_action(db, user, "context.create", "context", ctx.id, {"name": ctx.name})
        return _ctx_out(db, ctx)


@router.get("", response_model=list[ContextOut])
def list_contexts(
        search: Optional[str] = Query(None),
        skip: int = Query(0, ge=0),
        limit: int = Query(50, ge=1, le=200),
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        q = db.query(Context)
        if search:
                like = f"%{search.lower()}%"
                q = q.filter(Context.name.ilike(like))
        q = q.order_by(Context.created_at.desc()).offset(skip).limit(limit)
        return [_ctx_out(db, c) for c in q.all()]


@router.get("/{context_id}", response_model=ContextOut)
def get_context(
        context_id: UUID,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        return _ctx_out(db, ctx)


@router.patch("/{context_id}", response_model=ContextOut)
def update_context(
        context_id: UUID,
        payload: ContextUpdate,
        user: User = Depends(require_roles("admin", "reviewer")),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        if payload.name is not None:
                ctx.name = payload.name
        if payload.description is not None:
                ctx.description = payload.description
        if payload.metadata_json is not None:
                ctx.metadata_json = json.dumps(payload.metadata_json)
        db.commit()
        db.refresh(ctx)
        log_action(db, user, "context.update", "context", ctx.id)
        return _ctx_out(db, ctx)


@router.delete("/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_context(
        context_id: UUID,
        user: User = Depends(require_roles("admin", "reviewer")),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        context_engine.delete_context_vectors(ctx.id)
        db.delete(ctx)
        db.commit()
        log_action(db, user, "context.delete", "context", ctx.id)


@router.post("/{context_id}/documents", response_model=list[DocumentOut], status_code=status.HTTP_201_CREATED)
def add_document(
        context_id: UUID,
        payload: DocumentCreate,
        user: User = Depends(require_roles("admin", "reviewer")),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        docs = context_engine.add_document(
                db, ctx, payload.content, source=payload.source or "api"
        )
        log_action(db, user, "context.add_document", "context", ctx.id,
                   {"documents": len(docs), "source": payload.source})
        return [DocumentOut.model_validate(d) for d in docs]


@router.get("/{context_id}/documents", response_model=list[DocumentOut])
def list_documents(
        context_id: UUID,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        docs = db.query(ContextDocument).filter_by(context_id=ctx.id).order_by(ContextDocument.chunk_index).all()
        return [DocumentOut.model_validate(d) for d in docs]


@router.get("/{context_id}/search", response_model=list[SearchResult])
def search_context(
        context_id: UUID,
        q: str = Query(..., min_length=1),
        top_k: int = Query(5, ge=1, le=20),
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
):
        ctx = _get_context_or_404(db, context_id)
        return context_engine.search(ctx.id, q, top_k=top_k)