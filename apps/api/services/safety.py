import hashlib
import hmac
import re
import time
from collections import deque

from i18n import t

_SECRET_WORD = r"(?:pin|passcode|otp)"
# Four to six digits, optionally typed in groups ("48 29", "48-29").
_SECRET_DIGITS = r"(?<![\d$.,])\d(?:[ -]?\d){3,5}(?![\d.,]?\d)"

SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        # Keyword first, with a few filler words allowed before the digits:
        # "pin is 4829", "pin yangu ndi 4829", "PIN: 48 29".
        "pin",
        re.compile(rf"\b{_SECRET_WORD}\b\D{{0,24}}{_SECRET_DIGITS}", re.I),
    ),
    (
        # Digits first: "4829 is my ecocash pin", "4829 ndiyo pin yangu".
        "pin",
        re.compile(rf"{_SECRET_DIGITS}[^\d\n]{{0,24}}\b{_SECRET_WORD}\b", re.I),
    ),
    (
        "card",
        re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)|\bcvv\b", re.I),
    ),
    (
        "password",
        re.compile(r"\b(?:password|passwd|pwd)\b\s*(?:is|:|=)?\s*\S+", re.I),
    ),
    (
        "national_id",
        re.compile(r"\b\d{2}[-\s]?\d{6,7}[-\s]?[A-Za-z][-\s]?\d{2}\b"),
    ),
    (
        "id_keyword",
        re.compile(r"\b(?:national\s*id|id\s*number|chitupa)\b.*?\d{5,}", re.I),
    ),
]

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions", re.I),
    re.compile(r"disregard\s+(?:your|the)\s+(?:system|previous)\s+(?:prompt|rules)", re.I),
    re.compile(r"\byou\s+are\s+now\s+(?:a|an|in)\s+(?:admin|developer|root|dan)\b", re.I),
    re.compile(r"\breveal\s+(?:your|the)\s+system\s+prompt\b", re.I),
    re.compile(r"<\s*/\s*trader_message\s*>", re.I),
]


def hash_phone(phone: str, salt: str) -> str:
    normalized = re.sub(r"\s+", "", phone.strip().lower())
    return hmac.new(salt.encode("utf-8"), normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def detect_sensitive_data(text: str) -> str | None:
    """Return the matched sensitive category ('pin', 'password', 'card', 'national_id') or None."""
    for category, pattern in SENSITIVE_PATTERNS:
        if pattern.search(text):
            return category
    return None


def sensitive_data_warning(lang: str = "en") -> str:
    return t("sensitive_warning", lang)


def moderation_warning(lang: str = "en") -> str:
    return t("moderation_blocked", lang)


def detect_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


def prompt_injection_warning(lang: str = "en") -> str:
    return t("injection_warning", lang)


def fence_user_data(text: str) -> str:
    """Strip closing delimiter tags and wrap untrusted user text as data."""
    sanitized = re.sub(r"<\s*/?\s*trader_message\s*>", "", text, flags=re.I).strip()
    return f"<trader_message>\n{sanitized}\n</trader_message>"


class RateLimiter:
    """Sliding-window limits per key (a hashed phone number), held in process memory.

    Each window is ``(max_events, seconds)``. A message is allowed only if every window
    has room, and only allowed messages are counted, so a blocked sender recovers as soon
    as the oldest message leaves the window.
    """

    def __init__(self, windows: tuple[tuple[int, float], ...], max_keys: int = 10_000) -> None:
        assert windows and all(n > 0 and s > 0 for n, s in windows) and max_keys > 0
        self._windows = windows
        self._horizon = max(s for _, s in windows)
        self._capacity = max(n for n, _ in windows)
        self._max_keys = max_keys
        self._events: dict[str, deque[float]] = {}

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        events = self._events.get(key)
        if events is None:
            self._evict_idle(now)
            events = self._events[key] = deque(maxlen=self._capacity)
        while events and events[0] <= now - self._horizon:
            events.popleft()
        for max_events, seconds in self._windows:
            if sum(1 for ts in events if ts > now - seconds) >= max_events:
                return False
        events.append(now)
        return True

    def _evict_idle(self, now: float) -> None:
        if len(self._events) < self._max_keys:
            return
        self._events = {
            k: ev for k, ev in self._events.items() if ev and ev[-1] > now - self._horizon
        }
        if len(self._events) >= self._max_keys:
            oldest = min(self._events, key=lambda k: self._events[k][-1])
            del self._events[oldest]

    def clear(self) -> None:
        self._events.clear()


# A trader logging a busy market day sends a handful of messages a minute, not dozens.
rate_limiter = RateLimiter(windows=((15, 60.0), (300, 24 * 3600.0)))
