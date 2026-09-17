"""Redis search-cache tests.

Test env has no Redis, so lookups exercise the in-memory fallback. This asserts
the DESIRED behavior: the second identical search must skip the vector round
trip (cache hit), and a document write must invalidate (next search is a miss).
"""
import pytest

from app.services import search_cache
from app.services.metrics import SEARCH_CACHE


@pytest.fixture(autouse=True)
def _blank_cache():
    search_cache._mem = {}
    yield
    search_cache._mem = {}


@pytest.fixture()
def a_context(client, admin_headers):
    r = client.post("/api/v1/contexts", headers=admin_headers,
                    json={"name": "KB", "description": "d", "metadata_json": {"a": 1}})
    assert r.status_code == 201, r.text
    return r.json()


def test_second_search_hits_cache(client, admin_headers, a_context,
                                  deterministic_embeddings, monkeypatch):
    cid = a_context["id"]
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "Refund window is 30 days.", "source": "policy.md"})

    # Count how many times the vector store is actually queried.
    from app.services import context_engine

    calls = {"n": 0}
    real_coll = context_engine._get_collection

    def counting_collection(context_id, create=True):
        coll = real_coll(context_id, create)
        inner_query = coll.query

        def query(*a, **kw):
            calls["n"] += 1
            return inner_query(*a, **kw)

        coll.query = query
        return coll

    monkeypatch.setattr(context_engine, "_get_collection", counting_collection)

    q = {"q": "refund policy", "top_k": 3}
    r1 = client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers, params=q)
    assert r1.status_code == 200
    assert len(r1.json()) >= 1
    hits_after_first = calls["n"]

    r2 = client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers, params=q)
    assert r2.status_code == 200
    assert calls["n"] == hits_after_first  # served from cache, no vector query


def test_document_write_invalidates_cache(client, admin_headers, a_context,
                                          deterministic_embeddings, monkeypatch):
    from app.services import context_engine

    cid = a_context["id"]
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "Alpha content about refunds.", "source": "a.md"})

    q = {"q": "refund policy", "top_k": 3}
    client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers, params=q)
    assert search_cache.get(cid, "refund policy", 3) is not None  # cached

    # Adding a new document must drop all cached results for that context.
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "Beta content added later.", "source": "b.md"})
    assert search_cache.get(cid, "refund policy", 3) is None  # invalidated


def test_cache_metrics_track_hits_and_misses(client, admin_headers, a_context,
                                             deterministic_embeddings):
    cid = a_context["id"]
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "Metrics content.", "source": "m.md"})

    before_hit = SEARCH_CACHE.labels(result="hit")._value.get()
    before_miss = SEARCH_CACHE.labels(result="miss")._value.get()

    client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers,
               params={"q": "metrics content", "top_k": 2})  # miss + fill
    client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers,
               params={"q": "metrics content", "top_k": 2})  # hit

    assert SEARCH_CACHE.labels(result="miss")._value.get() == before_miss + 1
    assert SEARCH_CACHE.labels(result="hit")._value.get() == before_hit + 1


def test_disabled_cache_never_caches(monkeypatch, client, admin_headers, a_context,
                                     deterministic_embeddings):
    monkeypatch.setattr("app.config.settings.SEARCH_CACHE_ENABLED", False)
    cid = a_context["id"]
    client.post(f"/api/v1/contexts/{cid}/documents", headers=admin_headers,
                json={"content": "Disabled cache content.", "source": "d.md"})

    client.get(f"/api/v1/contexts/{cid}/search", headers=admin_headers,
               params={"q": "disabled", "top_k": 2})
    assert search_cache.get(cid, "disabled", 2) is None