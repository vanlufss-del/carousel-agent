from __future__ import annotations

import io
import re
from pathlib import Path

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile, InputMediaPhoto, Message

from bot.keyboards import approval_kb
from bot.states import Flow
from core.validators import validate_input_text
from orchestrator.pipeline import Pipeline
from orchestrator.session import SessionStore

log = structlog.get_logger(__name__)
router = Router()


_NUM_WORDS = {
    "перв": 1, "втор": 2, "трет": 3, "четверт": 4, "пят": 5,
    "шест": 6, "седьм": 7, "восьм": 8, "девят": 9, "десят": 10,
}


def _parse_target_indices(caption: str | None, max_index: int) -> list[int] | None:
    """Return list of slide indices (1-based) from caption, or None to fall back to all."""
    if not caption:
        return None
    c = caption.lower().strip()
    if any(w in c for w in ("все", "всем", "all", "каждом", "каждый")):
        return list(range(1, max_index + 1))
    digits = [int(x) for x in re.findall(r"\d+", c) if 1 <= int(x) <= max_index]
    if digits:
        return sorted(set(digits))
    for stem, idx in _NUM_WORDS.items():
        if stem in c and idx <= max_index:
            return [idx]
    return None


async def _download_photo_bytes(bot: Bot, message: Message) -> bytes:
    photo = message.photo[-1]
    buf = io.BytesIO()
    await bot.download(photo.file_id, destination=buf)
    return buf.getvalue()


async def _send_media_group_with_paths(
    message: Message, paths: list[Path], caption: str | None = None
) -> list[Message]:
    media: list[InputMediaPhoto] = []
    for i, p in enumerate(paths):
        kwargs = {"media": FSInputFile(str(p))}
        if i == 0 and caption:
            kwargs["caption"] = caption
        media.append(InputMediaPhoto(**kwargs))
    return await message.answer_media_group(media=media)


@router.message(F.text, StateFilter(Flow.IDLE, None))
async def on_new_text(
    message: Message, state: FSMContext, sessions: SessionStore, pipeline: Pipeline
) -> None:
    text = message.text or ""
    if text.startswith("/"):
        return

    ok, err = validate_input_text(text)
    if not ok:
        await message.answer(err)
        return

    await state.set_state(Flow.PROCESSING)
    status = await message.answer("Собираю карусель…")

    try:
        session = sessions.get(message.from_user.id)
        deck = await pipeline.generate(session, text=text)
        paths = await pipeline.render(session, mode="preview")
    except Exception as e:  # noqa: BLE001
        log.exception("pipeline.failed", error=str(e))
        await status.edit_text("Что-то сломалось при генерации. Попробуй ещё раз через минуту.")
        await state.set_state(Flow.IDLE)
        return

    await status.delete()
    await _send_media_group_with_paths(
        message, paths, caption=f"Превью · {len(deck.slides)} слайдов"
    )
    prompt = await message.answer(
        "Как тебе? ✅ Ok — соберу финал в 1080×1350. ✏️ Правки — напиши, что поменять.",
        reply_markup=approval_kb(),
    )
    sessions.get(message.from_user.id).approval_message_id = prompt.message_id
    await state.set_state(Flow.AWAITING_APPROVAL)


@router.message(F.photo, StateFilter(Flow.AWAITING_APPROVAL, Flow.AWAITING_EDIT_INSTRUCTION))
async def on_photo(
    message: Message,
    state: FSMContext,
    sessions: SessionStore,
    pipeline: Pipeline,
    bot: Bot,
) -> None:
    session = sessions.get(message.from_user.id)
    if session.deck is None:
        await message.answer("Сначала пришли текст — тогда можно будет ставить фон на слайды.")
        return

    total = len(session.deck.slides)
    indices = _parse_target_indices(message.caption, total)
    if indices is None:
        await message.answer(
            "Подпиши фото: номер слайда (напр. «слайд 3», «2, 4») или «все» — тогда поставлю фон."
        )
        return

    await state.set_state(Flow.PROCESSING)
    status = await message.answer("Ставлю фон и пересобираю превью…")

    try:
        data = await _download_photo_bytes(bot, message)
        for i in indices:
            session.backgrounds[i] = data
        pipeline.refresh_html(session)
        paths = await pipeline.render(session, mode="preview")
    except Exception as e:  # noqa: BLE001
        log.exception("photo.failed", error=str(e))
        await status.edit_text("Не смог применить фон. Попробуй ещё раз.")
        await state.set_state(Flow.AWAITING_APPROVAL)
        return

    await status.delete()
    applied = ", ".join(str(i) for i in indices)
    await _send_media_group_with_paths(
        message, paths, caption=f"Фон применён к слайдам: {applied}"
    )
    prompt = await message.answer(
        "Как сейчас? ✅ Ok или ✏️ Правки.",
        reply_markup=approval_kb(),
    )
    sessions.get(message.from_user.id).approval_message_id = prompt.message_id
    await state.set_state(Flow.AWAITING_APPROVAL)


@router.message(F.text, Flow.AWAITING_EDIT_INSTRUCTION)
async def on_edit_instruction(
    message: Message, state: FSMContext, sessions: SessionStore, pipeline: Pipeline
) -> None:
    instruction = (message.text or "").strip()
    if not instruction:
        await message.answer("Опиши правку текстом.")
        return

    # Local shortcut: "убери фон" / "убери фоны" — clear backgrounds without LLM call.
    low = instruction.lower()
    if any(p in low for p in ("убери фон", "убрать фон", "сними фон", "без фона")):
        session = sessions.get(message.from_user.id)
        if session.deck is None:
            await message.answer("Сессия пустая — пришли текст.")
            return
        await state.set_state(Flow.PROCESSING)
        status = await message.answer("Убираю фоны…")
        try:
            session.backgrounds.clear()
            pipeline.refresh_html(session)
            paths = await pipeline.render(session, mode="preview")
        except Exception as e:  # noqa: BLE001
            log.exception("bg.clear_failed", error=str(e))
            await status.edit_text("Не получилось. Попробуй ещё раз.")
            await state.set_state(Flow.AWAITING_APPROVAL)
            return
        await status.delete()
        await _send_media_group_with_paths(message, paths, caption="Фоны сняты")
        prompt = await message.answer("Как сейчас? ✅ Ok или ✏️ Правки.", reply_markup=approval_kb())
        sessions.get(message.from_user.id).approval_message_id = prompt.message_id
        await state.set_state(Flow.AWAITING_APPROVAL)
        return

    await state.set_state(Flow.PROCESSING)
    status = await message.answer("Перегенерирую с правками…")

    try:
        session = sessions.get(message.from_user.id)
        deck = await pipeline.generate(session, edit_instruction=instruction)
        paths = await pipeline.render(session, mode="preview")
    except Exception as e:  # noqa: BLE001
        log.exception("pipeline.edit_failed", error=str(e))
        await status.edit_text("Не получилось применить правку. Попробуй сформулировать иначе.")
        await state.set_state(Flow.AWAITING_APPROVAL)
        return

    await status.delete()
    await _send_media_group_with_paths(
        message, paths, caption=f"Обновил · {len(deck.slides)} слайдов"
    )
    prompt = await message.answer(
        "Как сейчас? ✅ Ok или ✏️ Правки ещё раз.",
        reply_markup=approval_kb(),
    )
    sessions.get(message.from_user.id).approval_message_id = prompt.message_id
    await state.set_state(Flow.AWAITING_APPROVAL)
