from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable

import structlog
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, TelegramObject

from bot.handlers import callbacks as cb_handlers
from bot.handlers import commands as cmd_handlers
from bot.handlers import text as text_handlers
from config.settings import get_settings
from orchestrator.pipeline import Pipeline
from orchestrator.session import SessionStore


def _setup_logging(level: str) -> None:
    logging.basicConfig(level=level.upper(), format="%(message)s")
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level.upper(), logging.INFO)
        ),
    )


def _make_access_guard(allowed: set[int]) -> Callable:
    async def guard(
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is not None and user.id not in allowed:
            return None
        return await handler(event, data)

    return guard


async def main() -> None:
    settings = get_settings()
    _setup_logging(settings.log_level)
    log = structlog.get_logger("bot.main")

    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher(storage=MemoryStorage())

    sessions = SessionStore(ttl_seconds=settings.session_ttl_seconds)
    pipeline = Pipeline()
    await pipeline.renderer.start()
    try:
        health = await pipeline.renderer.health()
        log.info("renderer.ready", **health)
    except Exception as e:  # noqa: BLE001
        log.warning("renderer.health_failed", error=str(e))
        log.error("bot.startup_aborted", reason="Renderer unavailable")
        await pipeline.renderer.stop()
        await bot.session.close()
        return

    if settings.allowed_ids:
        guard = _make_access_guard(settings.allowed_ids)
        dp.message.outer_middleware(guard)
        dp.callback_query.outer_middleware(guard)

    dp.include_router(cmd_handlers.router)
    dp.include_router(cb_handlers.router)
    dp.include_router(text_handlers.router)

    await bot.set_my_commands([
        BotCommand(command="start",  description="Начать заново"),
        BotCommand(command="help",   description="Как работает бот"),
        BotCommand(command="format", description="Выбрать формат карусели"),
        BotCommand(command="cancel", description="Сбросить сессию"),
        BotCommand(command="reload", description="Перечитать конфиг (владелец)"),
    ])

    log.info("bot.starting", model=settings.openai_model, renderer=settings.renderer_url)
    try:
        await dp.start_polling(bot, sessions=sessions, pipeline=pipeline)
    finally:
        log.info("bot.stopping")
        await pipeline.renderer.stop()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
