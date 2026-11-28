"""Embeddings: Ollama first, deterministic hash embedding as fallback.

Ollama (``/api/embeddings``) is tried when it is configured and reachable.
If it is not running — the normal case in CI, in tests, and on a fresh
machine — embedding falls back to a local hash embedding: each token is
hashed into a fixed-size vector, so documents sharing words score higher
than unrelated ones. That keeps retrieval, citations and the agent
working with no external service, and the API never fails to start
because an embedding provider is missing.

The hash embedding is a development fallback, not a production embedding
model. With Ollama running, ``nomic-embed-text`` (or the configured
model) is used instead and the mode is reported by /ingest/status.
"""

from __future__ import annotations

import hashlib
import math
import re

import httpx

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common words carry no topic signal; keeping them in the hash embedding
# makes unrelated questions score against every document.
_STOPWORDS = frozenset(
    "a an the and or of to in on for is are was were be been it its this that "
    "what when where which who whom how why do does did can could should would "
    "i you he she we they me him her us them my your his our their is it as at "
    "by with from about into over under after before between through during "
    "each other some any no not only own same so than too very just".split()
)


def _hash_vector(text: str, dim: int = 384) -> list[float]:
    """Deterministic token-hash embedding, L2-normalised."""
    vec = [0.0] * dim
    for token in _TOKEN_RE.findall(text.lower()):
        if token in _STOPWORDS:
            continue
        # Hash the token into a bucket; weight by 1 + log frequency is
        # overkill here — a plain count keeps the fallback transparent.
        bucket = int(hashlib.sha256(token.encode()).hexdigest(), 16) % dim
        vec[bucket] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0:
        return vec
    return [v / norm for v in vec]


class Embedder:
    """Embed text, preferring Ollama and falling back to hash embeddings."""

    def __init__(
        self,
        mode: str = "auto",
        base_url: str = "http://localhost:11434",
        model: str = "nomic-embed-text",
        dim: int = 384,
    ) -> None:
        self.mode = mode
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.dim = dim
        self._ollama_checked = False
        self._ollama_available = False
        self.active_mode = "hash"

    def _check_ollama(self) -> bool:
        if self._ollama_checked:
            return self._ollama_available
        self._ollama_checked = True
        if self.mode == "hash":
            self._ollama_available = False
            self.active_mode = "hash"
            return False
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=2.0)
            self._ollama_available = response.status_code == 200
        except Exception:
            self._ollama_available = False
        self.active_mode = "ollama" if self._ollama_available else "hash"
        return self._ollama_available

    def embed(self, text: str) -> list[float]:
        if self.mode != "hash" and self._check_ollama():
            try:
                response = httpx.post(
                    f"{self.base_url}/api/embeddings",
                    json={"model": self.model, "prompt": text},
                    timeout=10.0,
                )
                response.raise_for_status()
                vector = response.json()["embedding"]
                # Ollama models return their own dimension; store as-is.
                return [float(v) for v in vector]
            except Exception:
                self._ollama_available = False
                self.active_mode = "hash"
        return _hash_vector(text, self.dim)

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(text) for text in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity; 0.0 when lengths differ or a vector is empty."""
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)
