"""API key authentication + a tiny in-memory sliding-window rate limiter.

Production note: replace the in-memory limiter with Redis so it works across
multiple workers. The dependency interface stays the same.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Header

from .config import get_settings
from .errors import RateLimitError, UnauthorizedError

settings = get_settings()
_hits: dict[str, deque[float]] = defaultdict(deque)


def verify_api_key(x_api_key: str | None = Header(default=None)) -> str:
    """Validate the X-API-Key header and return the key (used as tenant id)."""
    if not x_api_key or x_api_key not in settings.api_keys:
        raise UnauthorizedError()

    now = time.monotonic()
    window = _hits[x_api_key]
    cutoff = now - 60.0
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        raise RateLimitError()
    window.append(now)
    return x_api_key
