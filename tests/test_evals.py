"""Phase 3 eval tests: golden set shape + scoring logic."""

import json
from pathlib import Path

from evals.run_evals import score_case

GOLDEN = Path(__file__).resolve().parent.parent / "evals" / "golden.json"


def test_golden_set_has_required_cases():
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 10
    ids = {case["id"] for case in cases}
    assert {
        "returns_opened",
        "returns_unopened",
        "shipping_standard",
        "order_lookup",
        "refund_needs_approval",
        "unknown_question_refusal",
    } <= ids
    for case in cases:
        assert case["question"]
        assert "expected_substrings" in case


def _body(answer="Opened electronics can be returned within 30 days.",
          sources=None, tools=None, status="done"):
    return {
        "answer": answer,
        "sources": sources if sources is not None else [
            {"doc_id": "returns-policy", "title": "Returns Policy", "score": 0.9}
        ],
        "tool_calls": [{"tool": t} for t in (tools or [])],
        "status": status,
        "pending_approval_id": None,
    }


def test_score_case_passes_on_match():
    case = {"id": "returns_opened",
            "expected_substrings": ["30 days"],
            "expected_doc": "returns-policy", "expected_tools": []}
    result = score_case(case, _body())
    assert result["correct"] is True
    assert result["cited_expected_doc"] is True


def test_score_case_fails_on_missing_substring_and_citation():
    case = {"id": "returns_opened",
            "expected_substrings": ["30 days"],
            "expected_doc": "returns-policy", "expected_tools": []}
    result = score_case(case, _body(answer="Something else entirely.", sources=[]))
    assert result["correct"] is False
    assert result["cited_expected_doc"] is False
    assert result["detail"]["missing_substrings"] == ["30 days"]


def test_score_case_checks_tools_and_status():
    case = {"id": "refund_needs_approval",
            "expected_substrings": ["approval"], "expected_tools": [],
            "expected_status": "awaiting_approval"}
    body = _body(answer="Approval APR-0001 is waiting.", sources=[], status="done")
    assert score_case(case, body)["correct"] is False
    body["status"] = "awaiting_approval"
    body["pending_approval_id"] = "APR-0001"
    assert score_case(case, body)["correct"] is True


def test_score_case_refusal_passes_only_when_nothing_cited():
    case = {"id": "unknown_question_refusal", "refusal": True}
    refused = _body(
        answer="I couldn't find anything relevant in the company documents.",
        sources=[],
    )
    assert score_case(case, refused)["correct"] is True
    assert score_case(case, _body())["correct"] is False
    cited = _body(
        answer="I couldn't find anything relevant in the company documents.",
        sources=[{"doc_id": "returns-policy", "title": "Returns Policy"}],
    )
    assert score_case(case, cited)["correct"] is False
