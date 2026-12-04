"""Structured logging with redaction of sensitive fields.

Financial values and credentials must never land in logs. The processor below
scrubs any key that looks like a secret or a money amount before the record is
rendered.
"""
from __future__ import annotations

import logging
import re
import sys

import structlog

SENSITIVE_KEYS = re.compile(
    r"(password|secret|token|totp|api_key|apikey|authorization|cookie|credential|"
    r"amount|price|value|invested|pnl|balance|quantity|nav|email)",
    re.IGNORECASE,
)


def _redact(_, __, event_dict: dict) -> dict:
    for key in list(event_dict.keys()):
        if key in ("event", "level", "timestamp", "logger"):
            continue
        if SENSITIVE_KEYS.search(key):
            event_dict[key] = "[redacted]"
    return event_dict


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=getattr(logging, level.upper(), logging.INFO))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            _redact,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer() if sys.stdout.isatty() else structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level.upper(), logging.INFO)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
    # Quiet noisy libraries
    for noisy in ("httpx", "urllib3", "celery", "passlib"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str = "investos"):
    return structlog.get_logger(name)
