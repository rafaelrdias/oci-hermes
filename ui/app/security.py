from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Iterable, Optional
from urllib.parse import urlparse


LOCAL_AGENT_HOSTS = {"127.0.0.1", "localhost", "::1"}
SESSION_ID_RE = re.compile(r"^[a-zA-Z0-9_.:-]{1,80}$")
AUTH_HEADER_RE = re.compile(r"(?i)(authorization\s*[:=]\s*)bearer\s+[^\s,;]+")
SENSITIVE_RE = re.compile(
    r"(?i)(authorization|api[_-]?key|token|secret|password|passwd|bearer)\s*[:=]\s*([^\s,;]+)"
)


class SecurityError(ValueError):
    """Raised when a request or configuration violates local security policy."""


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        events = self._events[key]
        while events and now - events[0] > self.window_seconds:
            events.popleft()
        if len(events) >= self.limit:
            return False
        events.append(now)
        return True


def is_valid_session_id(value: Optional[str]) -> bool:
    if value is None:
        return True
    return bool(SESSION_ID_RE.fullmatch(value))


def redact_sensitive(value: str) -> str:
    without_auth = AUTH_HEADER_RE.sub(lambda match: f"{match.group(1)}Bearer <redacted>", value)
    return SENSITIVE_RE.sub(lambda match: f"{match.group(1)}=<redacted>", without_auth)


def validate_agent_url(url: str, allow_remote: bool) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise SecurityError("Agent URL must use http or https.")
    if parsed.username or parsed.password:
        raise SecurityError("Agent URL must not include credentials.")
    if not parsed.hostname:
        raise SecurityError("Agent URL must include a hostname.")
    if parsed.scheme == "http" and parsed.hostname not in LOCAL_AGENT_HOSTS:
        raise SecurityError("Plain HTTP is only allowed for localhost agent endpoints.")
    if not allow_remote and parsed.hostname not in LOCAL_AGENT_HOSTS:
        raise SecurityError("Remote agent endpoints are disabled by default.")
    return url


def validate_origin(origin: Optional[str], host: str, allowed_origins: Iterable[str]) -> bool:
    if not origin:
        return True
    if origin in set(allowed_origins):
        return True
    parsed = urlparse(origin)
    return parsed.netloc == host
