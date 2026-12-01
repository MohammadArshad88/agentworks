"""Live pgvector test — skipped unless PGVECTOR_TEST_URL is set.

Run against a real Postgres + pgvector (e.g. the docker-compose db
service) with::

    PGVECTOR_TEST_URL=postgresql://agentworks:agentworks@localhost:5432/agentworks \
        pytest tests/test_pgvector_live.py -q
"""

import os

import pytest

DATABASE_URL = os.environ.get("PGVECTOR_TEST_URL", "")

pytestmark = pytest.mark.skipif(
    not DATABASE_URL, reason="PGVECTOR_TEST_URL not set (no live Postgres)"
)


def test_pgvector_live_roundtrip():
    from app.rag.pgvector_store import PgVectorStore

    store = PgVectorStore(DATABASE_URL, dim=3)
    try:
        assert store.add_chunks("live-doc", "Live Doc", ["hello world"], [[1, 0, 0]]) == 1
        assert store.doc_count() >= 1
        assert store.chunk_count() >= 1
        results = store.search([1, 0, 0], top_k=1)
        assert results
        assert results[0]["doc_id"] == "live-doc"
        assert results[0]["score"] > 0.99
        assert {"doc_id": "live-doc", "title": "Live Doc", "chunks": 1} in store.list_docs()
    finally:
        store.close()
