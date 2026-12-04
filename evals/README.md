# Evals (Phase 3)

Golden test set for the agent, run against the sample documents in
`data/docs/`.

## Files

- `golden.json` — 10 cases: return windows (30d opened / 60d unopened),
  shipping times and cost, order lookup, duplicate-charge ticket,
  refund pausing for approval, support hours, a damaged-item ticket,
  and one question with no evidence in the docs (must be refused,
  not answered).
- `run_evals.py` — runs the set through `POST /ask` and writes
  `report.json`.
- `report.json` — last run's report (regenerated on every run).

## Run

```bash
python evals/run_evals.py
```

## Metrics

- **Accuracy** — share of cases whose answer contains every expected
  substring (and, where set, the expected status and tools).
- **Citation coverage** — share of cases with an expected document
  whose sources cite that document.
- **Refusal rate** — share of no-evidence cases where the agent says
  it could not find anything instead of inventing an answer.

Thresholds (CI gates on these): accuracy ≥ 0.80, citation coverage
≥ 0.80, refusal rate = 1.00. The runner exits non-zero when a
threshold is missed.

The runner uses the hash embedding and no Ollama, so it runs in CI
and on a fresh machine. Scores will differ with Ollama embeddings,
but the thresholds are set for the deterministic fallback path.
