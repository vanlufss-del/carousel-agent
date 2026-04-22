"""Quick e2e: render a hand-built SlideDeck via the Node renderer service.
Run the renderer first, then:  python -m tests.e2e_render
"""
import asyncio
import os
import sys
import io

from core.models import Slide, SlideDeck
from orchestrator.session import Session
from orchestrator.pipeline import Pipeline


async def main() -> None:
    os.environ.setdefault("OPENAI_API_KEY", "sk-test")
    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "0:dummy")
    os.environ.setdefault("RENDERER_URL", "http://localhost:3000")

    deck = SlideDeck(slides=[
        Slide(
            preset_id="01-cover-hero",
            data={
                "kicker": "E2E · PYTHON + NODE",
                "title_html": "Phase 2 — <span class='gold'>миграция</span> прошла",
                "lead": "Python-бот собрал данные, Node-рендерер нарисовал PNG.",
            },
        ),
        Slide(
            preset_id="22-manifest",
            data={
                "kicker": "МАНИФЕСТ · MIGRATION",
                "theses": [
                    {"idx": "01", "text_html": "Один <span class='gold'>рендерер</span> на всех"},
                    {"idx": "02", "text_html": "22 <span class='gold'>пресета</span>, 8 форматов"},
                    {"idx": "03", "text_html": "Фото <span class='gold'>в слоты</span>, а не в фон"},
                    {"idx": "04", "text_html": "Без легаси <span class='gold'>три темы</span>"},
                ],
                "footer": "PRIBYTOK · v0.2",
            },
        ),
        Slide(
            preset_id="07-cta",
            data={
                "title_html": "Готов к <span class='gold'>продакшену</span>?",
                "lead": "Пайплайн зелёный. Остался запуск на твоих ключах.",
                "cta_word": "ЗАПУСК",
                "cta_desc": "Впиши OPENAI_API_KEY и TELEGRAM_BOT_TOKEN в .env и гони docker compose up.",
                "share_text": "Если увидел ошибку в превью — скинь скрин, починю.",
            },
        ),
    ])

    pipeline = Pipeline()
    await pipeline.renderer.start()
    try:
        health = await pipeline.renderer.health()
        print(f"renderer health: {health}")

        session = Session(user_id=999999)
        session.deck = deck

        paths = await pipeline.render(session, mode="preview")
        print(f"rendered {len(paths)} slides")
        for p in paths:
            size = p.stat().st_size
            print(f"  {p.name} · {size} bytes")
    finally:
        await pipeline.renderer.stop()


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    asyncio.run(main())
