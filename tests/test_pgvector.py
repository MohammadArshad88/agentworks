"""Phase 3 pgvector tests: store SQL + factory fallback, psycopg mocked.

No live Postgres is needed: a fake ``psycopg`` module records the SQL
the store issues and returns canned rows.
"""

import sys

import pytest

from app.rag.store import VectorStore
from app.state import create_vector_store


class FakeCursor:
    """Records execute() calls; returns canned rows per query."""

    def __init__(self, connection: "FakeConnection") -> None:
        self.connection = connection
        self._rows: list[tuple] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        self.connection.statements.append((sql, params))
        if "GROUP BY doc_id" in sql:
            self._rows = [("doc-a", "Doc A", 3), ("doc-b", "Doc B", 2)]
        elif "COUNT(DISTINCT doc_id)" in sql:
            self._rows = [(2,)]
        elif "COUNT(*)" in sql:
            self._rows = [(5,)]
        elif "ORDER BY embedding" in sql:
            self._rows = [
                ("doc-a#0", "doc-a", "Doc A", 0, "chunk text", 0.92),
                ("doc-b#0", "doc-b", "Doc B", 0, "other text", 0.41),
            ]
        else:
            self._rows = []
        return self

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None


class FakeConnection:
    def __init__(self) -> None:
        self.statements: list[tuple] = []

    def cursor(self):
        return FakeCursor(self)

    def close(self):
        pass


class FakePsycopg:
    """Fake psycopg module; connect() returns the shared fake connection."""

    def __init__(self, connection: FakeConnection) -> None:
        self._connection = connection

    def connect(self, *args, **kwargs):
        return self._connection


@pytest.fixture
def fake_pg(monkeypatch):
    connection = FakeConnection()
    monkeypatch.setitem(sys.modules, "psycopg", FakePsycopg(connection))
    return connection


def test_pgvector_store_creates_extension_and_table(fake_pg):
    from app.rag.pgvector_store import PgVectorStore

    PgVectorStore("postgresql://user:pass@localhost:5432/agentworks", dim=384)
    setup_sql = fake_pg.statements[0][0]
    assert "CREATE EXTENSION IF NOT EXISTS vector" in setup_sql
    assert "vector(384)" in setup_sql


def test_pgvector_store_add_and_search(fake_pg):
    from app.rag.pgvector_store import PgVectorStore

    store = PgVectorStore("postgresql://localhost/agentworks", dim=2)
    assert store.store_type == "pgvector"
    assert store.add_chunks("doc-a", "Doc A", ["chunk text"], [[0.1, 0.2]]) == 1
    sql_texts = [sql for sql, _ in fake_pg.statements]
    assert any("DELETE FROM chunks WHERE doc_id" in sql for sql in sql_texts)
    assert any("INSERT INTO chunks" in sql for sql in sql_texts)
    # Vector passed as a text literal cast to ::vector.
    insert_params = next(
        params for sql, params in fake_pg.statements if "INSERT INTO chunks" in sql
    )
    assert insert_params[-1] == "[0.1,0.2]"

    results = store.search([0.1, 0.2], top_k=2)
    assert len(results) == 2
    assert results[0]["doc_id"] == "doc-a"
    assert results[0]["score"] == 0.92
    assert results[0]["title"] == "Doc A"
    assert any("<=>" in sql for sql, _ in fake_pg.statements)


def test_pgvector_store_counts_and_list_docs(fake_pg):
    from app.rag.pgvector_store import PgVectorStore

    store = PgVectorStore("postgresql://localhost/agentworks", dim=2)
    assert store.doc_count() == 2
    assert store.chunk_count() == 5
    assert store.list_docs() == [
        {"doc_id": "doc-a", "title": "Doc A", "chunks": 3},
        {"doc_id": "doc-b", "title": "Doc B", "chunks": 2},
    ]


def test_pgvector_store_missing_psycopg_raises(monkeypatch):
    monkeypatch.setitem(sys.modules, "psycopg", None)
    from app.rag.pgvector_store import PgVectorStore

    with pytest.raises(RuntimeError, match="psycopg is required"):
        PgVectorStore("postgresql://localhost/agentworks")


def test_factory_falls_back_to_sqlite_when_postgres_unreachable(monkeypatch):
    class FailingPsycopg:
        def connect(self, *args, **kwargs):
            raise ConnectionError("connection refused")

    monkeypatch.setitem(sys.modules, "psycopg", FailingPsycopg())
    store = create_vector_store(
        database_url="postgresql://localhost/agentworks",
        vector_store_path=":memory:",
    )
    assert isinstance(store, VectorStore)
    assert store.store_type == "sqlite"


def test_factory_uses_sqlite_by_default():
    store = create_vector_store(vector_store_path=":memory:")
    assert isinstance(store, VectorStore)
    assert store.store_type == "sqlite"
