"""Settings tree handler — API keys, users, topics, threshold, log channel, language."""
from __future__ import annotations

import json
import logging
from aiogram import Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Topic, User, get_setting, set_setting
from src.i18n import t
from src.keyboards.settings import (
    LangCD, PermToggleCD, SettingsCD, ThresholdCD, IntervalCD,
    TopicCRUDCD,
    build_api_menu, build_channels_list,
    build_confirm_delete, build_interval_keyboard, build_language_keyboard,
    build_settings_menu, build_threshold_keyboard, build_topics_list,
    build_translation_model_keyboard, build_user_perms_keyboard,
)

logger = logging.getLogger(__name__)
router = Router()


class SettingsState(StatesGroup):
    enter_bot_token = State()
    enter_groq_key = State()
    enter_twitter_key = State()
    enter_chat_id_for_user = State()
    add_topic_en = State()
    add_topic_fa = State()
    enter_log_channel = State()
    enter_master_prompt = State()


async def show_settings_menu(callback: CallbackQuery, user: User, session: AsyncSession, state: FSMContext):
    await state.clear()
    lang = user.lang
    auto_fa = (await get_setting(session, "auto_translate_fa", "")) == "1"
    kb = build_settings_menu(lang, auto_fa=auto_fa)
    try:
        await callback.message.edit_text(t("settings_menu", lang), reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(t("settings_menu", lang), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "settings"))
async def cb_settings_main(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    if not db_user or not db_user.has_permission("settings"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    await show_settings_menu(callback, db_user, session, state)


# ── Auto-translate toggle ──────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "toggle_auto_fa"))
async def cb_toggle_auto_fa(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    if not db_user or not db_user.has_permission("settings"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    current = (await get_setting(session, "auto_translate_fa", "")) == "1"
    new_val = "" if current else "1"
    await set_setting(session, "auto_translate_fa", new_val)
    state_label = "✅ ON" if new_val == "1" else "❌ OFF"
    await callback.answer(f"🌐 Auto-translate: {state_label}", show_alert=True)
    await show_settings_menu(callback, db_user, session, state)


# ── AI Memory (Master Prompt) ────────────────────────────────────────────────

def _build_master_prompt_keyboard(lang: str) -> InlineKeyboardMarkup:
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    from src.keyboards.settings import SettingsCD
    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="settings").pack())
    edit = InlineKeyboardButton(text=t("btn_edit_master_prompt", lang), callback_data=SettingsCD(action="edit_master_prompt").pack())
    clear = InlineKeyboardButton(text=t("btn_clear_master_prompt", lang), callback_data=SettingsCD(action="clear_master_prompt").pack())
    return InlineKeyboardMarkup(inline_keyboard=[[edit, clear], [back]])


@router.callback_query(SettingsCD.filter(F.action == "master_prompt"))
async def cb_master_prompt_menu(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user or not db_user.has_permission("settings"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    lang = db_user.lang
    current = (await get_setting(session, "master_prompt", "")).strip()
    display = current or t("master_prompt_empty", lang)
    kb = _build_master_prompt_keyboard(lang)
    try:
        await callback.message.edit_text(
            t("master_prompt_menu", lang, prompt=display), reply_markup=kb, parse_mode="HTML"
        )
    except Exception:
        await callback.message.answer(
            t("master_prompt_menu", lang, prompt=display), reply_markup=kb, parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "edit_master_prompt"))
async def cb_edit_master_prompt(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(SettingsState.enter_master_prompt)
    await callback.message.answer(t("enter_master_prompt", db_user.lang), parse_mode="HTML")
    await callback.answer()


@router.message(SettingsState.enter_master_prompt)
async def handle_master_prompt(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    if not db_user:
        return
    lang = db_user.lang
    if message.text.strip() == "/skip":
        await set_setting(session, "master_prompt", "")
        await state.clear()
        await message.answer(t("master_prompt_cleared", lang))
        return
    await set_setting(session, "master_prompt", message.text.strip())
    await state.clear()
    await message.answer(t("master_prompt_saved", lang))


@router.callback_query(SettingsCD.filter(F.action == "clear_master_prompt"))
async def cb_clear_master_prompt(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    await set_setting(session, "master_prompt", "")
    await callback.answer(t("master_prompt_cleared", db_user.lang), show_alert=True)
    lang = db_user.lang
    kb = _build_master_prompt_keyboard(lang)
    try:
        await callback.message.edit_text(
            t("master_prompt_menu", lang, prompt=t("master_prompt_empty", lang)),
            reply_markup=kb, parse_mode="HTML"
        )
    except Exception:
        pass


# ── API Keys ───────────────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "api_keys"))
async def cb_api_keys(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    bot_token_set = bool(await get_setting(session, "bot_token"))
    groq_set = bool(await get_setting(session, "groq_api_key"))
    tw_set = bool(await get_setting(session, "twitter_bearer_token"))
    model = await get_setting(session, "translation_model", "llama-3.1-8b-instant")
    kb = build_api_menu(bot_token_set, groq_set, tw_set, model, lang)
    try:
        await callback.message.edit_text(t("api_menu", lang), reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(t("api_menu", lang), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "set_bot_token"))
async def cb_set_bot_token(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(SettingsState.enter_bot_token)
    await callback.message.answer(t("enter_bot_token", db_user.lang))
    await callback.answer()


@router.message(SettingsState.enter_bot_token)
async def handle_bot_token(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    await set_setting(session, "bot_token", message.text.strip())
    await state.clear()
    await message.answer(t("key_saved", db_user.lang))


@router.callback_query(SettingsCD.filter(F.action == "set_groq_key"))
async def cb_set_groq(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(SettingsState.enter_groq_key)
    await callback.message.answer(t("enter_groq_key", db_user.lang))
    await callback.answer()


@router.message(SettingsState.enter_groq_key)
async def handle_groq_key(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    await set_setting(session, "groq_api_key", message.text.strip())
    await state.clear()
    await message.answer(t("key_saved", db_user.lang))


@router.callback_query(SettingsCD.filter(F.action == "set_twitter_key"))
async def cb_set_twitter(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(SettingsState.enter_twitter_key)
    await callback.message.answer(t("enter_twitter_key", db_user.lang))
    await callback.answer()


@router.message(SettingsState.enter_twitter_key)
async def handle_twitter_key(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    await set_setting(session, "twitter_bearer_token", message.text.strip())
    await state.clear()
    await message.answer(t("key_saved", db_user.lang))


@router.callback_query(SettingsCD.filter(F.action == "set_trans_model"))
async def cb_set_trans_model(callback: CallbackQuery, db_user: User):
    if not db_user:
        await callback.answer()
        return
    kb = build_translation_model_keyboard(db_user.lang)
    try:
        await callback.message.edit_text(t("select_translation_model", db_user.lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_translation_model", db_user.lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "save_trans_model"))
async def cb_save_trans_model(callback: CallbackQuery, callback_data: SettingsCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    await set_setting(session, "translation_model", callback_data.val)
    await callback.answer(t("saved", db_user.lang), show_alert=True)


# ── Users & Permissions ────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "users"))
async def cb_users_menu(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user or not db_user.is_admin:
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    lang = db_user.lang
    await state.set_state(SettingsState.enter_chat_id_for_user)
    await callback.message.answer(t("enter_chat_id", lang))
    await callback.answer()


@router.message(SettingsState.enter_chat_id_for_user)
async def handle_user_chat_id(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    if not db_user:
        return
    lang = db_user.lang
    try:
        target_id = int(message.text.strip())
    except ValueError:
        await message.answer(t("user_not_found", lang))
        return

    result = await session.execute(select(User).where(User.chat_id == target_id))
    target = result.scalar_one_or_none()
    if not target:
        await message.answer(t("user_not_found", lang))
        return

    await state.clear()
    uname = target.username or str(target.chat_id)
    kb = build_user_perms_keyboard(target.chat_id, target.sections, target.allowed_channel_ids, lang)
    await message.answer(t("user_perms_title", lang, user=uname), reply_markup=kb, parse_mode="HTML")


@router.callback_query(PermToggleCD.filter())
async def cb_perm_toggle(callback: CallbackQuery, callback_data: PermToggleCD, db_user: User, session: AsyncSession):
    if not db_user or not db_user.is_admin:
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    lang = db_user.lang

    result = await session.execute(select(User).where(User.chat_id == callback_data.uid))
    target = result.scalar_one_or_none()
    if not target:
        await callback.answer("User not found", show_alert=True)
        return

    sections = target.sections
    section = callback_data.section
    if section in sections:
        sections.remove(section)
    else:
        sections.append(section)
    target.section_permissions = json.dumps(sections)
    await session.commit()

    uname = target.username or str(target.chat_id)
    kb = build_user_perms_keyboard(target.chat_id, sections, target.allowed_channel_ids, lang)
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass
    await callback.answer(t("perm_updated", lang))


# ── Topics ─────────────────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "topics"))
async def cb_topics_menu(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    lang = db_user.lang
    text = t("topics_menu", lang)
    if not topics:
        text += "\n\n" + t("no_topics", lang)
    kb = build_topics_list(list(topics), lang)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "add_topic"))
async def cb_add_topic(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(SettingsState.add_topic_en)
    await callback.message.answer(t("topic_add_name_en", db_user.lang))
    await callback.answer()


@router.message(SettingsState.add_topic_en)
async def handle_topic_en(message: Message, state: FSMContext, db_user: User):
    await state.update_data(topic_name_en=message.text.strip())
    await state.set_state(SettingsState.add_topic_fa)
    await message.answer(t("topic_add_name_fa", db_user.lang))


@router.message(SettingsState.add_topic_fa)
async def handle_topic_fa(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    name_en = data.get("topic_name_en", "")
    name_fa = message.text.strip()
    topic = Topic(name_en=name_en, name_fa=name_fa)
    session.add(topic)
    await session.commit()
    await state.clear()
    await message.answer(t("topic_saved", db_user.lang, name=name_en))


@router.callback_query(TopicCRUDCD.filter(F.action == "delete"))
async def cb_delete_topic(callback: CallbackQuery, callback_data: TopicCRUDCD, db_user: User):
    if not db_user:
        await callback.answer()
        return
    kb = build_confirm_delete("topic", callback_data.tid, db_user.lang)
    await callback.message.answer(t("confirm_delete", db_user.lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(TopicCRUDCD.filter(F.action == "confirm_delete"))
async def cb_confirm_delete_topic(callback: CallbackQuery, callback_data: TopicCRUDCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Topic).where(Topic.id == callback_data.tid))
    topic = result.scalar_one_or_none()
    if topic:
        await session.delete(topic)
        await session.commit()
    await callback.message.edit_text(t("topic_deleted", db_user.lang))
    await callback.answer()


# ── Duplicate threshold ────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "threshold"))
async def cb_threshold(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    val = int(await get_setting(session, "dedup_threshold", "80"))
    kb = build_threshold_keyboard(val, lang)
    try:
        await callback.message.edit_text(t("dup_threshold", lang, val=val), reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(t("dup_threshold", lang, val=val), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(ThresholdCD.filter())
async def cb_threshold_change(callback: CallbackQuery, callback_data: ThresholdCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    current = int(await get_setting(session, "dedup_threshold", "80"))
    new_val = max(10, min(99, current + callback_data.delta))
    await set_setting(session, "dedup_threshold", str(new_val))
    kb = build_threshold_keyboard(new_val, lang)
    try:
        await callback.message.edit_text(t("dup_threshold", lang, val=new_val), reply_markup=kb, parse_mode="HTML")
    except Exception:
        pass
    await callback.answer(t("threshold_updated", lang, val=new_val))


# ── Log channel ────────────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "log_channel"))
async def cb_log_channel(callback: CallbackQuery, state: FSMContext, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    current = await get_setting(session, "log_channel_id")
    status = current if current else t("log_channel_not_set", lang)
    await callback.message.answer(t("log_channel_menu", lang, status=status), parse_mode="HTML")
    await state.set_state(SettingsState.enter_log_channel)
    await callback.message.answer(t("enter_log_channel_id", lang))
    await callback.answer()


@router.message(SettingsState.enter_log_channel)
async def handle_log_channel(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    await set_setting(session, "log_channel_id", message.text.strip())
    await state.clear()
    await message.answer(t("log_channel_saved", db_user.lang))


# ── Scheduler interval ─────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "interval"))
async def cb_interval(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    val = await get_setting(session, "scheduler_interval_minutes", "5")
    kb = build_interval_keyboard(lang)
    try:
        await callback.message.edit_text(t("scheduler_interval", lang, val=val), reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(t("scheduler_interval", lang, val=val), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(IntervalCD.filter())
async def cb_interval_pick(callback: CallbackQuery, callback_data: IntervalCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    await set_setting(session, "scheduler_interval_minutes", str(callback_data.minutes))
    await callback.answer(t("interval_updated", db_user.lang, val=callback_data.minutes), show_alert=True)


# ── Language ───────────────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "language"))
async def cb_language_menu(callback: CallbackQuery, db_user: User):
    if not db_user:
        await callback.answer()
        return
    kb = build_language_keyboard(db_user.lang)
    try:
        await callback.message.edit_text(t("select_language", db_user.lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_language", db_user.lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(LangCD.filter())
async def cb_language_pick(callback: CallbackQuery, callback_data: LangCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    db_user.lang = callback_data.lang
    await session.commit()
    lang = callback_data.lang
    await callback.answer(t("lang_changed_fa", lang), show_alert=True)
    kb = build_settings_menu(lang)
    try:
        await callback.message.edit_text(t("settings_menu", lang), reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(t("settings_menu", lang), reply_markup=kb, parse_mode="HTML")
