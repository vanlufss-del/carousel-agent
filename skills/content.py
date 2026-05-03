from __future__ import annotations

import json
from typing import Any

import structlog

from config.settings import BRAND, get_settings
from core.catalog import PresetCatalog
from core.llm_client import LLMClient
from core.models import SlideDeck, TokenUsage

log = structlog.get_logger(__name__)


# Last-resort fallback deck: minimal valid carousel when LLM fails.
_FALLBACK_IDS = ["01-cover-hero", "13-news-reaction", "07-cta"]


def _build_format_constraints(fmt: dict[str, Any]) -> str:
    lines: list[str] = []
    allowed = fmt["allowed_presets"]
    seq = fmt["suggested_sequence"]
    if allowed:
        lines.append(f"ALLOWED_PRESETS: {', '.join(allowed)}")
        lines.append("Используй ТОЛЬКО пресеты из этого списка. Не выходи за рамки.")
    else:
        lines.append("ALLOWED_PRESETS: все 22 пресета из каталога.")
    if seq:
        lines.append(f"SUGGESTED_SEQUENCE: {' → '.join(seq)}")
        lines.append("Это рекомендация по порядку. Можно отклоняться, если текст требует.")
    return "\n".join(lines)


def _build_system_prompt(
    *, brand: dict[str, Any], fmt: dict[str, Any], catalog: PresetCatalog
) -> str:
    cl_min, cl_max = BRAND.carousel_limits()
    tpl = BRAND.system_template
    return tpl.format(
        brand_name=brand["brand"]["name"],
        brand_tagline=brand["brand"].get("tagline", ""),
        voice_rules=catalog.voice_text,
        preset_catalog=catalog.catalog_text,
        format_name=fmt["name"],
        format_description=fmt["description"],
        format_hint=fmt["hint"] or "(нет специфических подсказок)",
        format_constraints=_build_format_constraints(fmt),
        min_slides=cl_min,
        max_slides=cl_max,
    )


def _build_user_prompt(
    *,
    text: str,
    target_count: int,
    edit_instruction: str | None,
    previous_slides_json: str | None,
) -> str:
    parts = [
        f"TEXT:\n{text.strip()}",
        f"TARGET_SLIDE_COUNT: {target_count}",
    ]
    if edit_instruction:
        parts.append(f"EDIT_INSTRUCTION:\n{edit_instruction.strip()}")
    if previous_slides_json:
        parts.append(f"PREVIOUS_SLIDES:\n{previous_slides_json}")
    return "\n\n".join(parts)


def _sanitize(deck: SlideDeck, catalog: PresetCatalog) -> SlideDeck:
    """Filter unknown preset_ids, ensure last slide is 07-cta."""
    kept = [s for s in deck.slides if catalog.is_known(s.preset_id)]
    if not kept:
        # Return empty deck if no known presets found
        return SlideDeck(slides=[])
    # Force last = 07-cta if it's in our known set.
    if catalog.is_known("07-cta") and kept[-1].preset_id != "07-cta":
        cta_seen = next((s for s in kept if s.preset_id == "07-cta"), None)
        if cta_seen is not None:
            kept = [s for s in kept if s.preset_id != "07-cta"] + [cta_seen]
    deck.slides = kept
    return deck


class ContentSkill:
    def __init__(
        self,
        llm: LLMClient | None = None,
        catalog: PresetCatalog | None = None,
    ) -> None:
        self._llm = llm or LLMClient()
        self._catalog = catalog or PresetCatalog(get_settings().skill_path)

    @property
    def catalog(self) -> PresetCatalog:
        return self._catalog

    def reload_catalog(self) -> None:
        self._catalog.reload()

    async def generate(
        self,
        *,
        text: str,
        format_name: str | None = None,
        target_count: int | None = None,
        edit_instruction: str | None = None,
        previous: SlideDeck | None = None,
    ) -> tuple[SlideDeck, TokenUsage]:
        brand = BRAND.data
        fmt = BRAND.resolve_format(format_name)
        target = target_count or fmt["target_slides"]

        system_prompt = _build_system_prompt(
            brand=brand, fmt=fmt, catalog=self._catalog
        )
        user_prompt = _build_user_prompt(
            text=text,
            target_count=target,
            edit_instruction=edit_instruction,
            previous_slides_json=(
                json.dumps(previous.model_dump(), ensure_ascii=False)
                if previous is not None
                else None
            ),
        )

        llm_cfg = BRAND.llm_settings()
        deck, usage = await self._llm.generate_slides(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=float(llm_cfg.get("temperature", 0.7)),
            max_output_tokens=int(llm_cfg.get("max_output_tokens", 4000)),
        )
        deck = _sanitize(deck, self._catalog)
        if not deck.slides:
            log.warning("content.empty_deck_fallback")
            deck = SlideDeck(slides=[])  # caller will handle empty
        return deck, usage
