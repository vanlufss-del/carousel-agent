from __future__ import annotations

from pathlib import Path

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto

from bot.keyboards import approval_kb, format_kb
from bot.states import Flow
from config.settings import BRAND
from orchestrator.pipeline import Pipeline
from orchestrator.session import SessionStore

log = structlog.get_logger(__name__)
router = Router()


async def _send_album(
    chat_msg, paths: list[Path], caption: str | None = None
) -> None:
    media = [InputMediaPhoto(media=FSInputFile(str(p))) for p in paths]
    for i in range(0, len(media), 10):
        chunk = media[i : i + 10]
        if i == 0 and caption:
            chunk[0] = InputMediaPhoto(media=chunk[0].media, caption=caption)
        await chat_msg.answer_media_group(media=chunk)


@router.callback_query(F.data == "approve", Flow.AWAITING_APPROVAL)
async def on_approve(
    query: CallbackQuery, state: FSMContext, sessions: SessionStore, pipeline: Pipeline
) -> None:
    await state.set_state(Flow.RENDERING_FINAL)
    await query.answer("Рендерю финал…")
    try:
        await query.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001
        pass

    try:
        session = sessions.get(query.from_user.id)
        paths = await pipeline.render(session, mode="final")
    except Exception as e:  # noqa: BLE001
        log.exception("pipeline.final_failed", error=str(e))
        await query.message.answer("Финальный рендер упал. Нажми /cancel и попробуй заново.")
        await state.set_state(Flow.IDLE)
        return

    await _send_album(query.message, paths, caption="Готово. 1080×1350.")
    log.info(
        "session.completed",
        user_id=query.from_user.id,
        edits=len(sessions.get(query.from_user.id).edit_history),
        usage=sessions.get(query.from_user.id).usage_total.model_dump(),
    )
    sessions.reset(query.from_user.id)
    await state.set_state(Flow.IDLE)


@router.callback_query(F.data == "edit", Flow.AWAITING_APPROVAL)
async def on_edit(query: CallbackQuery, state: FSMContext) -> None:
    await query.answer()
    try:
        await query.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001
        pass
    await query.message.answer(
        "Напиши текстом, что поменять. Примеры:\n"
        "• «сделай заголовок первого слайда дерзче»\n"
        "• «убери четвёртый слайд»\n"
        "• «добавь слайд со статистикой»"
    )
    await state.set_state(Flow.AWAITING_EDIT_INSTRUCTION)


@router.callback_query(F.data == "cancel")
async def on_cancel(
    query: CallbackQuery, state: FSMContext, sessions: SessionStore
) -> None:
    sessions.reset(query.from_user.id)
    await state.set_state(Flow.IDLE)
    try:
        await query.message.edit_reply_markup(reply_markup=None)
    except Exception:  # noqa: BLE001
        pass
    await query.answer("Отменено.")
    await query.message.answer("Готов к новому тексту.")


def _format_summary_text(current: str) -> str:
    lines = ["Формат карусели — выбери один:"]
    for name in BRAND.format_order():
        f = BRAND.resolve_format(name)
        mark = " ← сейчас" if name == current else ""
        lines.append(f"{f['label']} — {f['description']}{mark}")
    return "\n".join(lines)


@router.callback_query(F.data.startswith("format:"))
async def on_format_pick(
    query: CallbackQuery, state: FSMContext, sessions: SessionStore, pipeline: Pipeline
) -> None:
    value = query.data.split(":", 1)[1]
    session = sessions.get(query.from_user.id)

    if value == "close":
        await query.answer("Закрыто.")
        try:
            await query.message.edit_reply_markup(reply_markup=None)
        except Exception:  # noqa: BLE001
            pass
        return

    if value == "open":
        await query.answer()
        await query.message.answer(
            _format_summary_text(session.format),
            reply_markup=format_kb(session.format),
        )
        return

    if value not in BRAND.formats() or value in ("default", "order"):
        await query.answer("Неизвестный формат.")
        return

    session.format = value
    session.touch()
    f = BRAND.resolve_format(value)
    await query.answer(f"Формат: {f['label']}")

    try:
        await query.message.edit_text(
            _format_summary_text(session.format),
            reply_markup=format_kb(session.format),
        )
    except Exception:  # noqa: BLE001
        pass

    # If there's already a deck — regenerate with the new format.
    if session.deck is not None and session.raw_text:
        status = await query.message.answer("Пересобираю в новом формате…")
        try:
            await pipeline.generate(session)
            paths = await pipeline.render(session, mode="preview")
        except Exception as e:  # noqa: BLE001
            log.exception("format.regenerate_failed", error=str(e))
            await status.edit_text("Не получилось пересобрать. Попробуй ещё раз.")
            return
        await status.delete()
        await _send_album(
            query.message, paths, caption=f"Превью · формат «{f['label']}»"
        )
        prompt = await query.message.answer(
            "Как сейчас? ✅ Ok или ✏️ Правки.", reply_markup=approval_kb()
        )
        session.approval_message_id = prompt.message_id
        await state.set_state(Flow.AWAITING_APPROVAL)
