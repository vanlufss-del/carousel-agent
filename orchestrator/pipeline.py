from __future__ import annotations

import time
from pathlib import Path

import structlog

from config.settings import TMP_DIR
from core.models import SlideDeck
from skills.content import ContentSkill
from skills.render import RenderSkill, RenderMode
from skills.template import TemplateSkill

from .session import Session

log = structlog.get_logger(__name__)


class Pipeline:
    def __init__(
        self,
        content: ContentSkill | None = None,
        templater: TemplateSkill | None = None,
        renderer: RenderSkill | None = None,
    ) -> None:
        self.content = content or ContentSkill()
        self.templater = templater or TemplateSkill()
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
            # New source text starts a fresh visual session; drop old backgrounds.
            session.backgrounds.clear()
        if edit_instruction:
            session.edit_history.append(edit_instruction)

        deck, usage = await self.content.generate(
            text=session.raw_text,
            edit_instruction=edit_instruction,
            previous=session.deck if edit_instruction else None,
            preset=session.preset,
        )
        session.deck = deck
        # Drop backgrounds whose index is no longer in the new deck.
        valid = {s.index for s in deck.slides}
        session.backgrounds = {i: b for i, b in session.backgrounds.items() if i in valid}
        session.html_per_slide = self.templater.render_deck(
            deck, session.backgrounds, session.theme
        )
        session.add_usage(usage)
        session.touch()
        return deck

    def refresh_html(self, session: Session) -> None:
        """Re-render HTML for current deck + current backgrounds. No LLM call."""
        assert session.deck is not None
        session.html_per_slide = self.templater.render_deck(
            session.deck, session.backgrounds, session.theme
        )
        session.touch()

    async def render(
        self,
        session: Session,
        mode: RenderMode,
    ) -> list[Path]:
        if not session.html_per_slide:
            assert session.deck is not None
            session.html_per_slide = self.templater.render_deck(
                session.deck, session.backgrounds, session.theme
            )
        out_dir = TMP_DIR / f"u{session.user_id}-{int(time.time())}-{mode}"
        return await self.renderer.render(session.html_per_slide, mode, out_dir)
