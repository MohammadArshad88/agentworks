"""Phase 2 test fixtures: isolated in-memory RAG store per test."""

import copy

import pytest

from app import state as app_state
from app.tools import records as record_tools


@pytest.fixture(autouse=True)
def isolated_state():
    """Fresh RAG / session / approval stores, and clean sample records."""
    app_state.reset_state(vector_store_path=":memory:")
    record_tools.TICKETS.clear()
    record_tools.SENT_EMAILS.clear()
    original_orders = copy.deepcopy(record_tools.ORDERS)
    yield
    record_tools.ORDERS[:] = original_orders
    record_tools.TICKETS.clear()
    record_tools.SENT_EMAILS.clear()
