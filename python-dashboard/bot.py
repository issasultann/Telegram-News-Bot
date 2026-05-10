"""Telegram bot entry point — aiogram 3 with MemoryStorage FSM."""
from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

logger = logging.getLogger(__name__)

_bot: Optional[Bot] = None
_dp: Optional[Dispatcher] = None
_polling_task: Optional[asyncio.Task] = None


def get_bot() -> Optional[Bot]:
    return _bot


async def _resolve_token() -> Optional[str]:
    """Get bot token from DB first, then fall back to env var."""
    token = os.getenv("BOT_TOKEN", "").strip()
    try:
        from src.db import AsyncSessionLocal, get_setting
        async with AsyncSessionLocal() as session:
            db_token = await get_setting(session, "bot_token")
            if db_token:
                token = db_token
    except Exception as exc:
        logger.warning("Could not read bot token from DB: %s", exc)
    return token or None


def _build_dispatcher() -> Dispatcher:
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    from src.middlewares.auth import DatabaseMiddleware
    dp.update.middleware(DatabaseMiddleware())

    from src.handlers.start import router as start_router
    from src.handlers.review import router as review_router
    from src.handlers.channels import router as channels_router
    from src.handlers.sources import router as sources_router
    from src.handlers.settings import router as settings_router
    from src.handlers.statistics import router as stats_router
    from src.handlers.channel_source import router as channel_source_router
    from src.handlers.routing import router as routing_router

    dp.include_router(start_router)
    dp.include_router(review_router)
    dp.include_router(channels_router)
    dp.include_router(sources_router)
    dp.include_router(settings_router)
    dp.include_router(stats_router)
    dp.include_router(channel_source_router)
    dp.include_router(routing_router)

    return dp


async def start_bot() -> None:
    """Initialise and start the bot polling loop as a background task."""
    global _bot, _dp, _polling_task

    token = await _resolve_token()
    if not token:
        logger.warning(
            "BOT_TOKEN not set — bot will not start. "
            "Set BOT_TOKEN env var or configure it via /start in Settings."
        )
        return

    try:
        _bot = Bot(
            token=token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        me = await _bot.get_me()
        logger.info("Bot started: @%s (%s)", me.username, me.first_name)
    except Exception as exc:
        logger.error("Failed to initialise bot: %s", exc)
        _bot = None
        return

    _dp = _build_dispatcher()

    async def _polling_loop():
        logger.info("Bot polling started")
        try:
            await _dp.start_polling(_bot, allowed_updates=["message", "callback_query", "channel_post"])
        except asyncio.CancelledError:
            logger.info("Bot polling cancelled")
        except Exception as exc:
            logger.error("Bot polling error: %s", exc, exc_info=True)

    _polling_task = asyncio.create_task(_polling_loop())


async def stop_bot() -> None:
    """Gracefully stop the bot."""
    global _bot, _dp, _polling_task

    if _polling_task and not _polling_task.done():
        _polling_task.cancel()
        try:
            await asyncio.wait_for(_polling_task, timeout=5)
        except (asyncio.CancelledError, asyncio.TimeoutError):
            pass

    if _dp:
        try:
            await _dp.storage.close()
        except Exception:
            pass

    if _bot:
        try:
            await _bot.session.close()
        except Exception:
            pass

    _bot = None
    _dp = None
    _polling_task = None
    logger.info("Bot stopped")
