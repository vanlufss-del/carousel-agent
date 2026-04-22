from __future__ import annotations

import time
from pathlib import Path

import structlog

from config.settings import TMP_DIR
from core.models import SlideDeck
from skills.content import ContentSkill
from skills.render import RenderMode, RenderSkill, build_slides_payload

from .session import Session

log = structlog.get_logger(__name__)


class Pipeline:
    def __init__(
        self,
        content: ContentSkill | None = None,
        renderer: RenderSkill | None = None,
    ) -> None:
        self.content = content or ContentSkill()
        self.renderer = renderer or RenderSkill()

    async def generate(
        self,
        session: Session,
        *,
        text: str | None = None,
        edit_instruction: str | None = None,
    ) -> SlideDeck:
        if text is not None:
            session.raw_text = text
            # New source text starts fresh visual session — drop attached images.
            session.images.clear()
        if edit_instruction:
            session.edit_history.append(edit_instruction)

        deck, usage = await self.content.generate(
            text=session.raw_text,
            edit_instruction=edit_instruction,
            previous=session.deck if edit_instruction else None,
            format_name=session.format,
        )
        session.deck = deck
        # Drop images whose slide index is out of range after regeneration.
        valid = set(range(1, len(deck.slides) + 1))
        session.images = {i: b for i, b in session.images.items() if i in valid}
        session.add_usage(usage)
        session.touch()
        return deck

    async def render(
        self,
        session: Session,
        mode: RenderMode,
    ) -> list[Path]:
        assert session.deck is not None, "render() called before generate()"
        payload = build_slides_payload(session.deck.slides, session.images)
        out_dir = TMP_DIR / f"u{session.user_id}-{int(time.time())}-{mode}"
        return await self.renderer.render(payload, mode, out_dir)
