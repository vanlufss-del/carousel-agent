from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Slide(BaseModel):
    """One carousel slide. preset_id refers to a PRIBYTOK carousel preset
    (e.g. '13-news-reaction'); data holds the fields defined by that preset's schema."""

    model_config = {"extra": "ignore"}

    preset_id: str
    data: dict[str, Any] = Field(default_factory=dict)


class SlideDeck(BaseModel):
    slides: list[Slide]


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
