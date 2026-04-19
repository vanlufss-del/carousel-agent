from __future__ import annotations

from typing import Any

import structlog

from config.settings import BRAND
from core.cache import LRUCache, hash_key
from core.llm_client import LLMClient
from core.models import SlideDeck, TokenUsage
from core.validators import clamp_count, enforce_limits, fix_structure

log = structlog.get_logger(__name__)


def _fmt_list(xs: list[str]) -> str:
    return ", ".join(xs)


def _build_system_prompt(brand: dict[str, Any], lim: dict[str, Any]) -> str:
    voice = brand["brand"]["voice"]
    tpl = BRAND.system_template
    return tpl.format(
        brand_name=brand["brand"]["name"],
        brand_tagline=brand["brand"].get("tagline", ""),
        voice_tone=_fmt_list(voice.get("tone", [])),
        voice_avoid=_fmt_list(voice.get("avoid", [])),
        title_max_chars=lim["title_max_chars"],
        body_max_chars=lim["body_max_chars"],
        list_max_items=lim["list_max_items"],
        list_item_max_chars=lim["list_item_max_chars"],
        list_item_title_max_chars=lim.get("list_item_title_max_chars", 32),
        quote_max_chars=lim["quote_max_chars"],
        eyebrow_max_chars=lim.get("eyebrow_max_chars", 28),
        keyword_max_chars=lim.get("keyword_max_chars", 18),
        cta_text_max_chars=lim.get("cta_text_max_chars", 180),
        total_slides_min=lim["total_slides"]["min"],
        total_slides_max=lim["total_slides"]["max"],
    )


def _build_user_prompt(
    *,
    text: str,
    target_count: int,
    edit_instruction: str | None,
    previous_slides_json: str | None,
    preset_name: str,
    preset_hint: str,
) -> str:
    parts = [
        f"TEXT:\n{text.strip()}",
        f"TARGET_SLIDE_COUNT: {target_count}",
        f"PRESET: {preset_name}",
    ]
    if preset_hint:
        parts.append(f"PRESET_GUIDANCE:\n{preset_hint}")
    if edit_instruction:
        parts.append(f"EDIT_INSTRUCTION:\n{edit_instruction.strip()}")
    if previous_slides_json:
        parts.append(f"PREVIOUS_SLIDES:\n{previous_slides_json}")
    return "\n\n".join(parts)


class ContentSkill:
    def __init__(self, llm: LLMClient | None = None) -> None:
        self._llm = llm or LLMClient()
        self._cache: LRUCache = LRUCache(max_items=128)

    async def generate(
        self,
        *,
        text: str,
        target_count: int | None = None,
        edit_instruction: str | None = None,
        previous: SlideDeck | None = None,
        preset: str | None = None,
    ) -> tuple[SlideDeck, TokenUsage]:
        brand = BRAND.data
        resolved = BRAND.resolve_preset(preset)
        lim = resolved["limits"]
        target = target_count or int(resolved["target_slides"])

        # Cache only "clean" first-pass generations, not edits.
        cache_key: str | None = None
        if not edit_instruction and previous is None:
            cache_key = hash_key(
                "content", text, target, brand["brand"]["name"], resolved["name"]
            )
            cached = self._cache.get(cache_key)
            if cached is not None:
                deck, usage = cached
                log.info("content.cache_hit", key=cache_key[:12])
                return deck.model_copy(deep=True), usage

        system_prompt = _build_system_prompt(brand, lim)
        user_prompt = _build_user_prompt(
            text=text,
            target_count=target,
            edit_instruction=edit_instruction,
            previous_slides_json=(
                previous.model_dump_json() if previous is not None else None
            ),
            preset_name=resolved["name"],
            preset_hint=resolved["tone_hint"],
        )

        deck, usage = await self._llm.generate_slides(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=float(brand["llm"]["temperature"]),
            max_output_tokens=int(brand["llm"]["max_output_tokens"]),
        )

        deck = fix_structure(deck)
        deck = enforce_limits(deck, lim)
        deck = clamp_count(deck, lim["total_slides"])

        if cache_key is not None:
            self._cache.set(cache_key, (deck.model_copy(deep=True), usage))
        return deck, usage
