"""Agent evals runner (Phase 3).

Runs the golden test set in ``evals/golden.json`` against the live API
(in-process, via FastAPI's TestClient) and writes ``evals/report.json``.

Metrics reported:
- accuracy — share of cases whose answer contains every expected
  substring (and, where set, the expected status and tools).
- citation coverage — share of cases with an expected document whose
  sources cite that document.
- refusal rate — share of no-evidence cases where the agent says it
  could not find anything instead of inventing an answer.

Usage: ``python evals/run_evals.py`` from the repo root. Exits non-zero
when accuracy < 0.80, citation coverage < 0.80, or refusal rate < 1.0,
so CI can gate on it. Runs with the hash embedding and no Ollama, so
it works in CI and on a fresh machine.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app import state as app_state  # noqa: E402
from app.main import app  # noqa: E402

REFUSAL_PHRASES = (
    "couldn't find anything",
    "could not find anything",
    "won't guess",
    "will not guess",
)

PASS_THRESHOLDS = {"accuracy": 0.80, "citation_coverage": 0.80, "refusal_rate": 1.0}


def score_case(case: dict, body: dict) -> dict:
    """Score one eval case against the /ask response body."""
    answer = str(body.get("answer", ""))
    lower = answer.lower()
    sources = body.get("sources", []) or []
    tool_names = {call.get("tool") for call in body.get("tool_calls", []) or []}
    cited_docs = {s.get("doc_id") for s in sources}

    missing_substrings = [
        s for s in case.get("expected_substrings", []) if s.lower() not in lower
    ]
    missing_tools = [
        t for t in case.get("expected_tools", []) if t not in tool_names
    ]
    status_ok = True
    if case.get("expected_status"):
        status_ok = body.get("status") == case["expected_status"]
        if status_ok and case["expected_status"] == "awaiting_approval":
            status_ok = bool(body.get("pending_approval_id"))

    if case.get("refusal"):
        refused = any(phrase in lower for phrase in REFUSAL_PHRASES)
        correct = refused and not sources
        detail = {"refused": refused, "cited_anything": bool(sources)}
        return {"id": case["id"], "correct": correct, "detail": detail}

    correct = not missing_substrings and not missing_tools and status_ok
    detail = {
        "missing_substrings": missing_substrings,
        "missing_tools": missing_tools,
        "status_ok": status_ok,
    }
    expected_doc = case.get("expected_doc")
    cited = None
    if expected_doc:
        cited = expected_doc in cited_docs
        detail["cited_expected_doc"] = cited
    return {
        "id": case["id"],
        "correct": correct,
        "cited_expected_doc": cited,
        "detail": detail,
    }


def run_evals(golden_path: Path | None = None) -> dict:
    """Run the golden set and return the report dict."""
    golden_path = golden_path or ROOT / "evals" / "golden.json"
    cases = json.loads(golden_path.read_text(encoding="utf-8"))["cases"]

    app_state.reset_state(vector_store_path=":memory:")
    client = TestClient(app)
    ingest = client.post("/ingest/sample")
    if ingest.status_code != 200 or ingest.json().get("total_docs", 0) == 0:
        raise RuntimeError(f"sample ingest failed: {ingest.status_code} {ingest.text}")

    results: list[dict] = []
    for case in cases:
        response = client.post(
            "/ask",
            json={"question": case["question"], "session_id": f"eval-{case['id']}"},
        )
        if response.status_code != 200:
            results.append(
                {
                    "id": case["id"],
                    "correct": False,
                    "cited_expected_doc": None,
                    "detail": {"error": f"HTTP {response.status_code}"},
                }
            )
            continue
        results.append(score_case(case, response.json()))

    total = len(results)
    correct = sum(1 for r in results if r["correct"])
    citable = [r for r in results if r.get("cited_expected_doc") is not None]
    cited = sum(1 for r in citable if r["cited_expected_doc"])
    refusal_cases = [r for r in results if r["detail"].get("refused") is not None]
    refused = sum(1 for r in refusal_cases if r["correct"])

    return {
        "total_cases": total,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "citation_coverage": round(cited / len(citable), 4) if citable else 0.0,
        "refusal_rate": round(refused / len(refusal_cases), 4)
        if refusal_cases
        else 0.0,
        "results": results,
    }


def main() -> int:
    report = run_evals()
    report_path = ROOT / "evals" / "report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"Cases: {report['total_cases']}")
    for result in report["results"]:
        mark = "PASS" if result["correct"] else "FAIL"
        print(f"  [{mark}] {result['id']}: {result['detail']}")
    print(f"Accuracy:          {report['accuracy']:.2%}")
    print(f"Citation coverage: {report['citation_coverage']:.2%}")
    print(f"Refusal rate:      {report['refusal_rate']:.2%}")
    print(f"Report: {report_path}")

    failed = [
        name
        for name, threshold in PASS_THRESHOLDS.items()
        if report[name] < threshold
    ]
    if failed:
        print(f"FAILED thresholds: {', '.join(failed)}")
        return 1
    print("All eval thresholds passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
