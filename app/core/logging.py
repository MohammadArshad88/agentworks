"""Structured logging setup.

One place owns the log format so every later phase (agent runs, RAG,
tools) logs the same way: timestamp, level, logger name, message.
Phase 2+ will add a run-id field to each record; the format here already
keeps that easy to add without touching call sites.
"""

import logging
import sys


def setup_logging(level: str = "INFO") -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        stream=sys.stdout,
        force=True,
    )
    return logging.getLogger("agentworks")
