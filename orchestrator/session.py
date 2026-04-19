from __future__ import annotations

import time
from dataclasses import dataclass, field

from config.settings import BRAND
from core.models import SlideDeck, TokenUsage


def _default_theme() -> str:
    return BRAND.default_theme()


@dataclass
class Session:
    user_id: int
    raw_text: str = ""
    deck: SlideDeck | None = None
    html_per_slide: list[str] = field(default_factory=list)
    edit_history: list[str] = field(default_factory=list)
    usage_total: TokenUsage = field(default_factory=TokenUsage)
    updated_at: float = field(default_factory=time.time)
    approval_message_id: int | None = None
    backgrounds: dict[int, bytes] = field(default_factory=dict)  # slide_index -> image bytes
    preset: str = "standard"
    theme: str = field(default_factory=_default_theme)

    def touch(self) -> None:
        self.updated_at = time.time()

    def is_stale(self, ttl_seconds: int) -> bool:
        return (time.time() - self.updated_at) > ttl_seconds

    def add_usage(self, u: TokenUsage) -> None:
        self.usage_total = TokenUsage(
            input_tokens=self.usage_total.input_tokens + u.input_tokens,
            output_tokens=self.usage_total.output_tokens + u.output_tokens,
            cached_tokens=self.usage_total.cached_tokens + u.cached_tokens,
        )


class SessionStore:
    def __init__(self, ttl_seconds: int = 1800) -> None:
        self._sessions: dict[int, Session] = {}
        self._ttl = ttl_seconds

    def get(self, user_id: int) -> Session:
        s = self._sessions.get(user_id)
        if s is None or s.is_stale(self._ttl):
            s = Session(user_id=user_id)
            self._sessions[user_id] = s
        return s

    def reset(self, user_id: int) -> None:
        self._sessions.pop(user_id, None)

    def gc(self) -> int:
        dead = [uid for uid, s in self._sessions.items() if s.is_stale(self._ttl)]
        for uid in dead:
            self._sessions.pop(uid, None)
        return len(dead)
