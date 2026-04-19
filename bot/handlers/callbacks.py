from __future__ import annotations

from pathlib import Path

import structlog
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, InputMediaPhoto

from bot.keyboards import approval_kb, theme_kb
from bot.states import Flow
from config.settings import BRAND
from orchestrator.pipeline import Pipeline
from orchestrator.session import SessionStore

log = structlog.get_logger(__name__)
router = Router()


async def _send_final_album(query: CallbackQuery, paths: list[Path]) -> None:
    media = [InputMediaPhoto(media=FSInputFile(str(p))) for p in paths]
    # Telegram: up to 10 items per media group.
    for i in range(0, len(media), 10):
        chunk = media[i : i + 10]
        if i == 0:
            chunk[0] = InputMediaPhoto(
                media=chunk[0].media, caption="Готово. 1080×1350."
            )
        await query.message.answer_media_group(media=chunk)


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

    await _send_final_album(query, paths)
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
        "• «добавь где-нибудь в середине слайд со статистикой»"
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


def _theme_summary_text(current: str) -> str:
    lines = ["Стиль карусели — выбери один из 3 шаблонов:"]
    for i, name in enumerate(BRAND.theme_order(), start=1):
        t = BRAND.resolve_theme(name)
        mark = " (сейчас)" if name == current else ""
        lines.append(f"{i}. {t['label']}{mark} — {t['description']}")
    return "\n".join(lines)


async def _send_preview_album(message, paths: list[Path], caption: str) -> None:
    media = [InputMediaPhoto(media=FSInputFile(str(p))) for p in paths]
    if media:
        media[0] = InputMediaPhoto(media=media[0].media, caption=caption)
    await message.answer_media_group(media=media)


@router.callback_query(F.data.startswith("theme:"))
async def on_theme_pick(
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

    if value not in BRAND.themes() or value in ("default", "order"):
        await query.answer("Неизвестный шаблон.")
        return

    session.theme = value
    session.touch()
    t = BRAND.resolve_theme(value)
    await query.answer(f"Шаблон: {t['label']}")

    try:
        await query.message.edit_text(
            _theme_summary_text(session.theme),
            reply_markup=theme_kb(session.theme),
        )
    except Exception:  # noqa: BLE001
        pass

    # If there's already a deck, re-render preview with new theme. No LLM call.
    if session.deck is not None:
        try:
            pipeline.refresh_html(session)
            paths = await pipeline.render(session, mode="preview")
        except Exception as e:  # noqa: BLE001
            log.exception("theme.rerender_failed", error=str(e))
            await query.message.answer("Шаблон сохранён, но пересобрать превью не вышло.")
            return
        await _send_preview_album(query.message, paths, caption=f"Превью в шаблоне «{t['label']}»")
        prompt = await query.message.answer(
            "Как сейчас? ✅ Ok или ✏️ Правки.", reply_markup=approval_kb()
        )
        session.approval_message_id = prompt.message_id
        await state.set_state(Flow.AWAITING_APPROVAL)
