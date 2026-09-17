"""Context management + ingestion tests (embeddings are mocked)."""
import pytest


@pytest.fixture()
def a_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers,
                    json={"name": "KB", "description": "d", "metadata_json": {"a": 1}})
    assert r.status_code == 201, r.text
    return r.json()


def test_create_context_requires_reviewer(client, user_headers):
    r = client.post("/api/v1/contexts", headers=user_headers, json={"name": "KB"})
    assert r.status_code == 403


def test_context_crud(client, admin_headers, a_context):
    cid = a_context["id"]
    # list
    assert [c["id"] for c in client.get("/api/v1/contexts", headers=admin_headers).json()] == [cid]
    # get
    got = client.get(f"/api/v1/contexts/{cid}", headers=admin_headers)
    assert got.status_code == 200 and got.json()["name"] == "KB"
    # patch
    p = client.patch(f"/api/v1/contexts/{cid}", headers=admin_headers, json={"name": "KB2"})
    assert p.json()["name"] == "KB2"
    # delete
    d = client.delete(f"/api/v1/contexts/{cid}", headers=admin_headers)
    assert d.status_code == 204
    assert client.get(f"/api/v1/contexts/{cid}", headers=admin_headers).status_code == 404


def test_context_requires_auth(client):
    assert client.post("/api/v1/contexts", json={"name": "x"}).status_code == 401
    assert client.get("/api/v1/contexts").status_code == 401


def test_add_document_and_search(client, admin_headers, a_context, deterministic_embeddings):
    cid = a_context["id"]
    r = client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                    json={"content": "Refund policy allows returns within 30 days.", "source": "policy.md"})
    assert r.status_code == 201
    docs = r.json()
    assert len(docs) >= 1
    assert docs[0]["source"] == "policy.md"

    # search returns the chunk (deterministic vectors, top_k>=1)
    s = client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers,
                   params={"q": "refund policy", "top_k": 3})
    assert s.status_code == 200
    assert len(s.json()) >= 1
    assert "Refund" in s.json()[0]["content"]

    # list documents
    ld = client.get(f"/api/v1/contexts/{cid}/documents", headers=admin_headers)
    assert len(ld.json()) == len(docs)


def test_add_document_invalid_embeddings_empty(client, admin_headers, a_context, deterministic_embeddings):
    cid = a_context["id"]
    r = client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                    json={"content": "   "})
    assert r.status_code == 201
    assert r.json() == []


def test_search_empty_context_returns_empty(client, admin_headers, a_context, deterministic_embeddings):
    s = client.get(f"/api/v1/contexts/{a_context['id']}/search", headers=admin_headers,
                   params={"q": "anything"})
    assert s.status_code == 200 and s.json() == []


def test_ingestion_batch_upload(client, admin_headers, a_context, deterministic_embeddings):
    cid = a_context["id"]
    r = client.post("/api/v1/ingestion/batch", headers=admin_headers,
                    data={"context_id": cid},
                    files={"file": ("notes.txt", b"Hello world lines of text for indexing.", "text/plain")})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["chunks_indexed"] >= 1


def test_ingestion_unsupported_type(client, admin_headers, a_context):
    r = client.post("/api/v1/ingestion/batch", headers=admin_headers,
                    data={"context_id": a_context["id"]},
                    files={"file": ("notes.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 422


def test_search_metrics_and_document_count(client, admin_headers, a_context, deterministic_embeddings):
    cid = a_context["id"]
    assert a_context["document_count"] == 0
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "alpha beta gamma", "source": "s.md"})
    got = client.get(f"/api/v1/contexts/{cid}", headers=admin_headers).json()
    assert got["document_count"] == 1


def test_ingestion_invalid_context_id(client, admin_headers):
    r = client.post("/api/v1/ingestion/batch", headers=admin_headers,
                    data={"context_id": "not-a-uuid"},
                    files={"file": ("a.txt", b"hi", "text/plain")})
    assert r.status_code == 422