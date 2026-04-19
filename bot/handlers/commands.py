from __future__ import annotations

import structlog
from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from bot.keyboards import theme_kb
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
    await message.answer(
        f"Привет. Пришли текстовую заметку — соберу из неё карусель в стиле {BRAND.data['brand']['name']}.\n\n"
        f"Лимиты: 200–5000 символов. Обычно выходит 5–10 слайдов."
    )


@router.message(Command("help"))
async def on_help(message: Message) -> None:
    await message.answer(
        "Как работать:\n"
        "1) Пришли текст (200–5000 символов).\n"
        "2) Посмотри превью и нажми ✅ Ok или ✏️ Правки.\n"
        "3) В режиме правок — текстом опиши, что поменять.\n\n"
        "Шаблоны слайдов (4):\n"
        "• hook — открывающий заголовок\n"
        "• list — 2–4 пункта нумерованным списком\n"
        "• quote — цитата крупно\n"
        "• cta — призыв к действию (последний слайд)\n\n"
        "Как выбрать шаблон вручную — просто напиши в тексте или в правках:\n"
        "• «3-й слайд — цитата»\n"
        "• «второй сделай list»\n"
        "• «шаблоны: hook, list, quote, list, cta»\n"
        "• «сделай все списками»\n"
        "• «сделай 6 слайдов»\n\n"
        "Первый слайд всегда hook, последний всегда cta — это правило бренда.\n\n"
        "Фон-фото на слайды:\n"
        "• после превью пришли фото с подписью «слайд 3» — поставлю его фоном\n"
        "• «слайд 2, 4» — применит к нескольким\n"
        "• «все» — общий фон для всех слайдов\n"
        "• «убери фон» в режиме правок — снимет все фоны\n\n"
        "Пресеты (формат карусели):\n"
        "• standard — 6 слайдов, сбалансированный\n"
        "• teaser — 4 слайда, короткий и резкий\n"
        "• deep — 10 слайдов, подробное объяснение\n"
        "• quote-heavy — 7 слайдов, много цитат\n"
        "• list-only — 6 слайдов, почти все — списки\n"
        "Переключить: /preset teaser (или /presets — покажет список).\n\n"
        "Шаблоны оформления — /style. Три варианта:\n"
        "1. Классика — золотая рамка, лого + счётчик сверху, тёмный фон.\n"
        "2. Редакционный — без рамки, @хэндл и «Листай дальше» снизу, чередование тёмный/светлый.\n"
        "3. Карточки — скруглённые слайды, карточные раскладки, финальный градиент на CTA.\n"
        "Цвета (чёрный + золото + кремовый) во всех темах фирменные.\n\n"
        "Команды: /start, /help, /presets, /preset, /style, /cancel, /reload (только для владельца)."
    )


@router.message(Command("cancel"))
async def on_cancel(message: Message, state: FSMContext, sessions: SessionStore) -> None:
    sessions.reset(message.from_user.id)
    await state.set_state(Flow.IDLE)
    await message.answer("Сессия сброшена. Присылай новый текст.")


def _format_presets_list() -> str:
    lines = ["Доступные пресеты:"]
    for name in BRAND.preset_names():
        p = BRAND.resolve_preset(name)
        lines.append(f"• {name} ({p['target_slides']} сл.) — {p['description']}")
    lines.append("")
    lines.append("Выбрать: /preset <имя>. Например: /preset teaser")
    return "\n".join(lines)


@router.message(Command("presets"))
async def on_presets(message: Message, sessions: SessionStore) -> None:
    session = sessions.get(message.from_user.id)
    text = _format_presets_list() + f"\n\nСейчас у тебя: {session.preset}"
    await message.answer(text)


@router.message(Command("preset"))
async def on_preset(message: Message, sessions: SessionStore) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(_format_presets_list())
        return
    name = parts[1].strip().lower()
    if name not in BRAND.preset_names():
        await message.answer(
            f"Не знаю пресет «{name}». " + _format_presets_list()
        )
        return
    session = sessions.get(message.from_user.id)
    session.preset = name
    session.touch()
    p = BRAND.resolve_preset(name)
    await message.answer(
        f"Пресет: {name} · {p['target_slides']} слайдов.\n"
        f"{p['description']}\n\n"
        f"Пришли текст — соберу в этом формате. Если уже есть превью — "
        f"нажми ✏️ Правки и напиши «пересобери», перегенерирую с новым пресетом."
    )


def _theme_summary(current: str) -> str:
    lines = ["Стиль карусели — выбери один из 3 шаблонов:"]
    for i, name in enumerate(BRAND.theme_order(), start=1):
        t = BRAND.resolve_theme(name)
        mark = " (сейчас)" if name == current else ""
        lines.append(f"{i}. {t['label']}{mark} — {t['description']}")
    return "\n".join(lines)


@router.message(Command("style"))
async def on_style(message: Message, sessions: SessionStore) -> None:
    session = sessions.get(message.from_user.id)
    await message.answer(
        _theme_summary(session.theme),
        reply_markup=theme_kb(session.theme),
    )


@router.message(Command("reload"))
async def on_reload(message: Message, pipeline) -> None:
    if not _is_owner(message.from_user.id):
        await message.answer("Только владелец может перезагружать конфиг.")
        return
    BRAND.reload()
    pipeline.templater.reload_assets()
    await message.answer("brand_config.yaml, system_template.md и assets перечитаны.")
    log.info("config.reloaded", by=message.from_user.id)
