from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class TemplateType(str, Enum):
    HOOK = "hook"
    QUOTE = "quote"
    LIST = "list"
    CTA = "cta"


class Slide(BaseModel):
    """One carousel slide. Extra fields are accepted and ignored to tolerate minor LLM drift."""

    model_config = {"extra": "ignore"}

    index: int = Field(..., ge=1, le=20)
    template_type: TemplateType
    title: str = Field(..., min_length=1)
    body: str | None = None
    items: list[str] | None = None
    author: str | None = None
    eyebrow: str | None = None          # small stamp above the title
    keyword: str | None = None          # cta: keyword for comments
    cta_text: str | None = None         # cta: text to the right of keyword

    @field_validator("items")
    @classmethod
    def _strip_items(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned = [x.strip() for x in v if x and x.strip()]
        return cleaned or None


class SlideDeck(BaseModel):
    slides: list[Slide]


class RenderJob(BaseModel):
    mode: Literal["preview", "final"]
    html_per_slide: list[str]
    width: int
    height: int
    scale: int
    quality: int | None = None


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
