"""/start handler — resets all FSM state and shows the main menu."""
from __future__ import annotations

import logging
from aiogram import Router, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import User
from src.i18n import t
from src.keyboards.main_menu import MenuCallback, build_main_menu

logger = logging.getLogger(__name__)
router = Router()


async def show_main_menu(target: Message | CallbackQuery, user: User, state: FSMContext):
    """Clear FSM, show the 5-button main menu. Works for both Message and Callback."""
    await state.clear()
    lang = user.lang if user else "fa"
    name = getattr(target.from_user, "first_name", "") or "User"
    text = t("welcome", lang, name=name)
    kb = build_main_menu(lang)

    if isinstance(target, CallbackQuery):
        try:
            await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except Exception:
            await target.message.answer(text, reply_markup=kb, parse_mode="HTML")
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, db_user: User, is_new_user: bool, session: AsyncSession):
    """Handle /start — clear state, show menu, notify if first admin."""
    if is_new_user and db_user and db_user.is_admin:
        await message.answer(t("first_admin", db_user.lang))

    if not db_user:
        await message.answer("Error initializing user. Please try again.")
        return

    await show_main_menu(message, db_user, state)


@router.callback_query(MenuCallback.filter(F.action == "main"))
async def cb_back_to_main(callback: CallbackQuery, state: FSMContext, db_user: User):
    """Back to main menu from any sub-section."""
    if not db_user:
        await callback.answer()
        return
    await show_main_menu(callback, db_user, state)


@router.callback_query(MenuCallback.filter(F.action == "review"))
async def cb_menu_review(callback: CallbackQuery, state: FSMContext, db_user: User):
    """Main menu → Review."""
    if not db_user:
        await callback.answer()
        return
    if not db_user.has_permission("review"):
        await callback.answer(t("no_permission", db_user.lang), show_alert=True)
        return
    from src.handlers.review import show_source_selector
    await show_source_selector(callback, db_user, state)


@router.callback_query(MenuCallback.filter(F.action == "channels"))
async def cb_menu_channels(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    """Main menu → Channels."""
    if not db_user:
        await callback.answer()
        return
    if not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang), show_alert=True)
        return
    from src.handlers.channels import show_channels_menu
    await show_channels_menu(callback, db_user, session)


@router.callback_query(MenuCallback.filter(F.action == "statistics"))
async def cb_menu_statistics(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    """Main menu → Statistics."""
    if not db_user:
        await callback.answer()
        return
    if not db_user.has_permission("statistics"):
        await callback.answer(t("no_permission", db_user.lang), show_alert=True)
        return
    from src.handlers.statistics import show_statistics
    await show_statistics(callback, db_user, session)


@router.callback_query(MenuCallback.filter(F.action == "settings"))
async def cb_menu_settings(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    """Main menu → Settings."""
    if not db_user:
        await callback.answer()
        return
    if not db_user.has_permission("settings"):
        await callback.answer(t("no_permission", db_user.lang), show_alert=True)
        return
    from src.handlers.settings import show_settings_menu
    await show_settings_menu(callback, db_user, session, state)


@router.callback_query(MenuCallback.filter(F.action == "sources"))
async def cb_menu_sources(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    """Main menu → Sources."""
    if not db_user:
        await callback.answer()
        return
    if not db_user.has_permission("sources"):
        await callback.answer(t("no_permission", db_user.lang), show_alert=True)
        return
    from src.handlers.sources import show_sources_menu
    await show_sources_menu(callback, db_user, session, state)


@router.callback_query(F.data == "noop")
async def cb_noop(callback: CallbackQuery):
    """Silently ack display-only buttons (e.g. threshold value label)."""
    await callback.answer()
