"""Offline smoke test: render each template type to HTML and check essentials."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.models import Slide, SlideDeck, TemplateType  # noqa: E402
from skills.template import TemplateSkill  # noqa: E402


def make_deck() -> SlideDeck:
    return SlideDeck(
        slides=[
            Slide(index=1, template_type=TemplateType.HOOK, title="Память врёт под стрессом", body="Без чек-листа ты пропустишь пункт."),
            Slide(
                index=2,
                template_type=TemplateType.LIST,
                title="Чек-лист сделки",
                items=[
                    "Направление тренда",
                    "Ключевой уровень",
                    "Подтверждение на младшем ТФ",
                    "Размер позиции от риска",
                ],
            ),
            Slide(index=3, template_type=TemplateType.QUOTE, title="Стоп и цель — до входа. Не после.", author="правило системы"),
            Slide(index=4, template_type=TemplateType.CTA, title="Сделай свой чек-лист", body="Пять строк. Распечатай. Держи перед монитором."),
        ]
    )


def test_render_html_smoke() -> None:
    tpl = TemplateSkill()
    deck = make_deck()
    htmls = tpl.render_deck(deck)
    assert len(htmls) == len(deck.slides)
    for html in htmls:
        assert "<html" in html
        assert "class=\"slide" in html
        assert "progress" in html


if __name__ == "__main__":
    tpl = TemplateSkill()
    deck = make_deck()
    out_dir = ROOT / "tmp" / "smoke_html"
    out_dir.mkdir(parents=True, exist_ok=True)
    for i, html in enumerate(tpl.render_deck(deck), start=1):
        (out_dir / f"slide_{i:02d}.html").write_text(html, encoding="utf-8")
    print(f"Wrote {len(deck.slides)} HTML files to {out_dir}")
