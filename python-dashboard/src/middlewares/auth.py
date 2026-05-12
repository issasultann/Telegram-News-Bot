"""Auth + DB session middleware for aiogram 3."""
from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update, Message, CallbackQuery

from src.db import AsyncSessionLocal, get_or_create_user

logger = logging.getLogger(__name__)


class DatabaseMiddleware(BaseMiddleware):
    """Attaches an async DB session and the current User model to every handler."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with AsyncSessionLocal() as session:
            data["session"] = session

            from_user = None
            if isinstance(event, Update):
                if event.message:
                    from_user = event.message.from_user
                elif event.callback_query:
                    from_user = event.callback_query.from_user
                # channel_post has no from_user (posted by the channel itself)
                # session is already injected above; db_user stays None

            if from_user:
                try:
                    user, is_new = await get_or_create_user(
                        session,
                        chat_id=from_user.id,
                        username=from_user.username,
                    )
                    data["db_user"] = user
                    data["is_new_user"] = is_new
                except Exception as exc:
                    logger.error("DatabaseMiddleware user lookup error: %s", exc)
                    data["db_user"] = None
                    data["is_new_user"] = False
            else:
                data["db_user"] = None
                data["is_new_user"] = False

            result = await handler(event, data)
            return result


def require_permission(section: str):
    """Decorator that checks user has access to a section before running handler."""
    def decorator(func: Callable) -> Callable:
        import functools

        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            from src.i18n import t

            data = kwargs if kwargs else {}
            for arg in args:
                if isinstance(arg, dict):
                    data = arg
                    break

            db_user = kwargs.get("db_user") or data.get("db_user")

            if db_user is None:
                return

            if not db_user.has_permission(section):
                lang = getattr(db_user, "lang", "fa")
                event = args[0] if args else None
                if isinstance(event, CallbackQuery):
                    await event.answer(t("no_permission", lang), show_alert=True)
                elif isinstance(event, Message):
                    await event.answer(t("no_permission", lang))
                return

            return await func(*args, **kwargs)

        return wrapper
    return decorator
