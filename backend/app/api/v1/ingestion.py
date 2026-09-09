import csv
import io
import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from ...database import get_db
from ...models import Context, User
from ...services import context_engine
from ...services.audit import log_action
from ..deps import require_roles

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


def _extract_text(filename: str, data: bytes) -> list[str]:
        """Return a list of text blocks from TXT, CSV, or JSON uploads."""
        name = filename.lower()
        if name.endswith(".txt") or name.endswith(".md"):
                return [data.decode("utf-8", errors="replace")]
        if name.endswith(".csv"):
                reader = csv.reader(io.StringIO(data.decode("utf-8", errors="replace")))
                blocks = []
                for row in reader:
                        blocks.append(" ".join(cell.strip() for cell in row if cell.strip()))
                return blocks
        if name.endswith(".json"):
                raw = json.loads(data.decode("utf-8", errors="replace"))
                if isinstance(raw, dict):
                        # flatten string values
                        return [str(v) for k, v in raw.items() if isinstance(v, (str, int, float))]
                if isinstance(raw, list):
                        return [str(item) for item in raw]
                return [str(raw)]
        raise HTTPException(status_code=422, detail="Unsupported file type (txt, md, csv, json)")


@router.post("/batch", status_code=status.HTTP_201_CREATED)
async def batch_ingest(
        context_id: str = Form(...),
        file: UploadFile = File(...),
        user: User = Depends(require_roles("admin", "reviewer")),
        db: Session = Depends(get_db),
):
        """Upload a TXT/MD/CSV/JSON file; chunk & index into a context."""
        try:
                ctx_id = UUID(context_id)
        except ValueError:
                raise HTTPException(status_code=422, detail="Invalid context_id")

        ctx = db.get(Context, ctx_id)
        if ctx is None:
                raise HTTPException(status_code=404, detail="Context not found")

        data = await file.read()
        blocks = _extract_text(file.filename or "upload", data)

        total_chunks = 0
        for block in blocks:
                docs = context_engine.add_document(db, ctx, block, source=file.filename or "upload")
                total_chunks += len(docs)

        log_action(db, user, "ingestion.batch", "context", ctx_id,
                   {"file": file.filename, "blocks": len(blocks), "chunks": total_chunks})
        return {"file": file.filename, "blocks": len(blocks), "chunks_indexed": total_chunks}