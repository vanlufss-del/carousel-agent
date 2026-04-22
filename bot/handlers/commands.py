from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards import format_kb
from bot.states import Flow
from config.settings import BRAND, get_settings
from orchestrator.session import SessionStore

log = structlog.get_logger(__name__)
router = Router()


def _is_owner(user_id: int) -> bool:
    owner = get_settings().owner_id
    return owner is not None and user_id == owner


@router.message(CommandStart())
async def on_start(message: Message, state: FSMContext) -> None:
    await state.set_state(Flow.IDLE)
    lo, hi = BRAND.input_limits()
    await message.answer(
        f"Привет. Пришли текст (200–{hi} символов) — соберу карусель "
        f"в стиле {BRAND.data['brand']['name']}.\n\n"
        "Формат выбирается в `/format`. По умолчанию — 🤖 AI выбирает пресеты сам."
    )


@router.message(Command("help"))
async def on_help(message: Message) -> None:
    lo, hi = BRAND.input_limits()
    lines = [
        f"Как работать:",
        f"1) Пришли текст ({lo}–{hi} символов).",
        "2) Посмотри превью, жми ✅ Ok или ✏️ Правки.",
        "3) В режиме правок — текстом опиши, что поменять.",
        "",
        "Фон-фото на слайды:",
        "• после превью пришли фото с подписью «слайд 3» — поставлю его в слот преcета",
        "• поддерживаются пресеты: обложка, новость, график, интервью, full-bleed, цитата X/TG, отзыв",
        "",
        "Формат карусели (`/format`):",
    ]
    for name in BRAND.format_order():
        f = BRAND.resolve_format(name)
        lines.append(f"• {f['label']} — {f['description']}")
    lines.append("")
    lines.append("Команды: /start, /help, /format, /cancel, /reload (владелец).")
    await message.answer("\n".join(lines))


@router.message(Command("cancel"))
async def on_cancel(message: Message, state: FSMContext, sessions: SessionStore) -> None:
    sessions.reset(message.from_user.id)
    await state.set_state(Flow.IDLE)
    await message.answer("Сессия сброшена. Присылай новый текст.")


def _format_summary_text(current: str) -> str:
    lines = ["Формат карусели — выбери один:"]
    for name in BRAND.format_order():
        f = BRAND.resolve_format(name)
        mark = " ← сейчас" if name == current else ""
        lines.append(f"{f['label']} — {f['description']}{mark}")
    return "\n".join(lines)


@router.message(Command("format"))
async def on_format(message: Message, sessions: SessionStore) -> None:
    session = sessions.get(message.from_user.id)
    await message.answer(
        _format_summary_text(session.format),
        reply_markup=format_kb(session.format),
    )


@router.message(Command("reload"))
async def on_reload(message: Message, pipeline) -> None:
    if not _is_owner(message.from_user.id):
        await message.answer("Только владелец может перезагружать конфиг.")
        return
    BRAND.reload()
    pipeline.content.reload_catalog()
    await message.answer("brand_config.yaml, system_template.md и каталог пресетов перечитаны.")
    log.info("config.reloaded", by=message.from_user.id)
