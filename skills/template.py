from __future__ import annotations

import base64
import mimetypes
import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from markupsafe import Markup, escape

from config.settings import ASSETS_DIR, BRAND, TEMPLATES_DIR
from core.models import Slide, SlideDeck, TemplateType


_GOLD_HI_RE = re.compile(r"\*\*(.+?)\*\*")


def gold_hi_filter(text: str | None) -> Markup:
    if not text:
        return Markup("")
    escaped = str(escape(text))
    replaced = _GOLD_HI_RE.sub(r'<span class="gold-hi">\1</span>', escaped)
    return Markup(replaced)


def gold_accent_filter(text: str | None) -> Markup:
    """Cards theme: **word** -> <span class='accent'>word</span>."""
    if not text:
        return Markup("")
    escaped = str(escape(text))
    replaced = _GOLD_HI_RE.sub(r'<span class="accent">\1</span>', escaped)
    return Markup(replaced)


def split_item(item: str) -> tuple[str, str]:
    """'Title — description' -> ('Title', 'description'). Em- or en-dash both work."""
    for sep in (" — ", " – ", " - "):
        if sep in item:
            t, _, d = item.partition(sep)
            return t.strip(), d.strip()
    return item.strip(), ""


def _file_to_data_uri(path: Path) -> str | None:
    if not path.exists():
        return None
    mime, _ = mimetypes.guess_type(path.name)
    mime = mime or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


class TemplateSkill:
    def __init__(self) -> None:
        self._env = Environment(
            loader=FileSystemLoader(str(TEMPLATES_DIR)),
            autoescape=select_autoescape(["html", "xml"]),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["gold_hi"] = gold_hi_filter
        self._env.filters["gold_accent"] = gold_accent_filter
        self._env.globals["split_item"] = split_item
        self._assets = self._load_assets()

    def _load_assets(self) -> dict[str, str | None]:
        return {
            "logo_uri":     _file_to_data_uri(ASSETS_DIR / "img" / "logo.png"),
            "bg_dark_uri":  _file_to_data_uri(ASSETS_DIR / "img" / "bg-dark.jpg"),
            "bg_light_uri": _file_to_data_uri(ASSETS_DIR / "img" / "bg-light.jpg"),
        }

    def reload_assets(self) -> None:
        self._assets = self._load_assets()

    def _bg_to_uri(self, data: bytes) -> str:
        mime = "image/jpeg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            mime = "image/webp"
        encoded = base64.b64encode(data).decode("ascii")
        return f"data:{mime};base64,{encoded}"

    def _slide_context(
        self,
        slide: Slide,
        total: int,
        brand: dict[str, Any],
        bg_uri: str | None,
        theme: dict[str, Any],
    ) -> dict[str, Any]:
        assets = dict(self._assets)
        assets["slide_bg_uri"] = bg_uri

        # Classic/editorial themes: keep the 3-axis classes, alternate bg per slide index.
        style_frame = theme.get("frame", "")
        style_chrome = theme.get("chrome", "")
        style_bg = theme.get("bg", "")
        if style_bg == "bg-alternate":
            style_bg = "bg-dark" if slide.index % 2 == 1 else "bg-light"

        # Cards theme: last slide (CTA usually) -> gradient; else alternate dark/light.
        if theme.get("name") == "cards":
            if slide.index == total:
                cards_bg = "gradient"
            else:
                cards_bg = "dark" if slide.index % 2 == 1 else "light"
        else:
            cards_bg = ""

        return {
            "slide": slide,
            "total": total,
            "brand": brand["brand"],
            "visual": brand["visual"],
            "assets": assets,
            "theme": theme,
            "style": {
                "frame_class": style_frame,
                "chrome_class": style_chrome,
                "bg_class": style_bg,
                "chrome_name": theme.get("chrome", "").replace("chrome-", ""),
                "frame_name": theme.get("frame", "").replace("frame-", ""),
                "cards_bg": cards_bg,
            },
            "progress_pct": (slide.index / total * 100.0) if total else 0.0,
        }

    def _template_name(self, t: TemplateType, theme: dict[str, Any]) -> str:
        sub = theme.get("template_dir", "")
        return f"{sub}/{t.value}.html" if sub else f"{t.value}.html"

    def render_slide_html(
        self,
        slide: Slide,
        total: int,
        bg_bytes: bytes | None = None,
        theme: dict[str, Any] | None = None,
    ) -> str:
        brand = BRAND.data
        resolved = theme or BRAND.resolve_theme(None)
        tpl = self._env.get_template(self._template_name(slide.template_type, resolved))
        bg_uri = self._bg_to_uri(bg_bytes) if bg_bytes else None
        return tpl.render(**self._slide_context(slide, total, brand, bg_uri, resolved))

    def render_deck(
        self,
        deck: SlideDeck,
        backgrounds: dict[int, bytes] | None = None,
        theme_name: str | None = None,
    ) -> list[str]:
        total = len(deck.slides)
        backgrounds = backgrounds or {}
        resolved = BRAND.resolve_theme(theme_name)
        return [
            self.render_slide_html(s, total, backgrounds.get(s.index), resolved)
            for s in deck.slides
        ]
