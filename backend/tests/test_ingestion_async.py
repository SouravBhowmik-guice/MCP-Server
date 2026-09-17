"""Async ingestion worker tests.

The endpoint returns immediately (202 + job id); a worker thread processes the
file. Tests poll the job row until it reaches a terminal state (or the timeout
expires — which fails the test with a helpful message).
"""
import time

import pytest

from app.database import SessionLocal
from app.models import IngestionJob


@pytest.fixture()
def a_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers,
                    json={"name": "KB", "description": "d", "metadata_json": {"a": 1}})
    assert r.status_code == 201, r.text
    return r.json()


def _wait_for_terminal(job_id, timeout=15.0) -> IngestionJob:
    deadline = time.time() + timeout
    db = SessionLocal()
    try:
        while time.time() < deadline:
            row = db.get(IngestionJob, job_id)
            if row is None:
                time.sleep(0.05)
                continue
            db.expire_all()
            row = db.get(IngestionJob, job_id)
            if row.status in ("completed", "failed", "error"):
                return row
            time.sleep(0.05)
        raise AssertionError(f"job {job_id} never reached a terminal state; "
                             f"last status={row.status}")
    finally:
        db.close()


def test_async_ingest_queues_and_completes(client, admin_headers, a_context,
                                           deterministic_embeddings):
    r = client.post("/api/v1/ingestion/async", headers=admin_headers,
                    data={"context_id": a_context["id"]},
                    files={"file": ("kb.txt", b"Refund policy allows returns within 30 days.",
                                    "text/plain")})
    assert r.status_code == 202, r.text
    body = r.json()
    assert body["status"] == "queued"
    assert body["blocks"] == 1

    job = _wait_for_terminal(body["job_id"])
    assert job.status == "completed"
    assert job.chunks_indexed >= 1

    # The document is queryable once indexing finished.
    poll = client.get(f"/api/v1/ingestion/jobs/{body['job_id']}", headers=admin_headers)
    assert poll.status_code == 200, poll.text
    assert poll.json()["status"] == "completed"

    search = client.get(f"/api/v1/contexts/{a_context['id']}/search",
                        headers=admin_headers, params={"q": "refund policy", "top_k": 3})
    assert search.status_code == 200
    assert len(search.json()) >= 1


def test_async_ingest_missing_context(client, admin_headers):
    import uuid
    r = client.post("/api/v1/ingestion/async", headers=admin_headers,
                    data={"context_id": str(uuid.uuid4())},
                    files={"file": ("kb.txt", b"hi", "text/plain")})
    assert r.status_code == 404, r.text


def test_async_ingest_requires_reviewer(client, user_headers, a_context):
    r = client.post("/api/v1/ingestion/async", headers=user_headers,
                    data={"context_id": a_context["id"]},
                    files={"file": ("kb.txt", b"hi", "text/plain")})
    assert r.status_code == 403


def test_job_poll_requires_reviewer(client, user_headers, a_context):
    import uuid
    r = client.get(f"/api/v1/ingestion/jobs/{uuid.uuid4()}", headers=user_headers)
    assert r.status_code == 403