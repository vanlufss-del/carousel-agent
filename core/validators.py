from __future__ import annotations

from typing import Any

from .models import Slide, SlideDeck, TemplateType


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rstrip()
    return cut + "…"


def enforce_limits(deck: SlideDeck, limits: dict[str, Any]) -> SlideDeck:
    title_max = int(limits.get("title_max_chars", 55))
    body_max = int(limits.get("body_max_chars", 260))
    item_max = int(limits.get("list_item_max_chars", 140))
    quote_max = int(limits.get("quote_max_chars", 160))
    list_cap = int(limits.get("list_max_items", 4))
    eyebrow_max = int(limits.get("eyebrow_max_chars", 28))
    keyword_max = int(limits.get("keyword_max_chars", 18))
    cta_text_max = int(limits.get("cta_text_max_chars", 180))

    for s in deck.slides:
        if s.template_type == TemplateType.QUOTE:
            s.title = _truncate(s.title, quote_max)
        else:
            # Don't count the ** markers against the title limit.
            raw_len = len(s.title.replace("**", ""))
            if raw_len > title_max:
                s.title = _truncate(s.title, title_max + 4)  # 2 pairs of **
        if s.body:
            s.body = _truncate(s.body, body_max)
        if s.items:
            s.items = [_truncate(it, item_max) for it in s.items][:list_cap]
        if s.eyebrow:
            s.eyebrow = _truncate(s.eyebrow, eyebrow_max)
        if s.keyword:
            s.keyword = _truncate(s.keyword, keyword_max)
        if s.cta_text:
            s.cta_text = _truncate(s.cta_text, cta_text_max)
    return deck


def fix_structure(deck: SlideDeck) -> SlideDeck:
    """First slide -> hook, last slide -> cta. Reindex from 1.
    Middle slides keeping `hook`/`cta` get demoted to `list` (safest fallback)."""
    slides = deck.slides
    if not slides:
        return deck

    slides[0].template_type = TemplateType.HOOK
    slides[-1].template_type = TemplateType.CTA

    for s in slides[1:-1]:
        if s.template_type in (TemplateType.HOOK, TemplateType.CTA):
            s.template_type = TemplateType.LIST

    for s in slides:
        if s.template_type == TemplateType.LIST and not s.items:
            s.template_type = TemplateType.QUOTE
        if s.template_type == TemplateType.QUOTE and (not s.title or len(s.title) < 3):
            s.template_type = TemplateType.HOOK

    for i, s in enumerate(slides, start=1):
        s.index = i
    return deck


def clamp_count(deck: SlideDeck, total_range: dict[str, int]) -> SlideDeck:
    lo, hi = int(total_range.get("min", 5)), int(total_range.get("max", 10))
    slides = deck.slides
    if len(slides) > hi:
        last = slides[-1]
        slides = slides[: hi - 1] + [last]
    if len(slides) < lo:
        # Never invent content — accept short decks down to 3 as a floor.
        pass
    deck.slides = slides
    for i, s in enumerate(deck.slides, start=1):
        s.index = i
    return deck


def validate_input_text(text: str) -> tuple[bool, str]:
    stripped = text.strip()
    if len(stripped) < 200:
        return False, "Текст слишком короткий. Минимум 200 символов — иначе нечего разбивать на слайды."
    if len(stripped) > 5000:
        return False, "Текст слишком длинный. Сократи до 5000 символов — так карусель получится плотнее."
    return True, ""
