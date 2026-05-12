"""Sources management handler — list, add, delete sources."""
from __future__ import annotations

import json
import logging
from aiogram import Bot, Router, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Channel, Source, Topic, User
from src.i18n import t
from src.keyboards.settings import (
    SettingsCD, SourceCRUDCD, SourceCategoryCD, SourceTypeSelectCD,
    TargetChPickCD, TypeCategoryCD,
    build_category_picker_for_source, build_sources_list,
    build_confirm_delete, build_source_type_selector,
    build_target_channels_picker,
)

logger = logging.getLogger(__name__)
router = Router()


class SourceState(StatesGroup):
    add_url = State()
    add_language = State()
    add_filters = State()
    add_prompt = State()
    add_category = State()          # waits for SourceCategoryCD callback
    add_type_category = State()     # user typing a new category name
    add_target_channels = State()   # waits for TargetChPickCD callbacks


async def show_sources_menu(callback: CallbackQuery, user: User, session: AsyncSession, state: FSMContext):
    result = await session.execute(select(Source).where(Source.active == True))
    sources = result.scalars().all()
    lang = user.lang
    text = t("sources_menu", lang)
    if not sources:
        text += "\n\n" + t("no_sources", lang)
    kb = build_sources_list(list(sources), lang)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "sources"))
async def cb_sources_menu(callback: CallbackQuery, db_user: User, session: AsyncSession, state: FSMContext):
    if not db_user or not db_user.has_permission("sources"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    await show_sources_menu(callback, db_user, session, state)


@router.callback_query(SettingsCD.filter(F.action == "add_source"))
async def cb_add_source_start(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.clear()
    lang = db_user.lang
    kb = build_source_type_selector(lang)
    await callback.message.answer(t("source_add_type", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(SourceTypeSelectCD.filter())
async def cb_source_type_selected(
    callback: CallbackQuery,
    callback_data: SourceTypeSelectCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    stype = callback_data.stype
    await state.update_data(src_type=stype)
    await state.set_state(SourceState.add_url)
    lang = db_user.lang
    if stype == "channel":
        # hint already contains the "enter URL" instruction
        await callback.message.answer(t("source_channel_hint", lang), parse_mode="HTML")
    else:
        await callback.message.answer(t("source_add_url", lang))
    await callback.answer()


@router.message(SourceState.add_url)
async def handle_source_url(message: Message, state: FSMContext, db_user: User, bot: Bot):
    url = message.text.strip()
    await state.update_data(src_url=url)
    lang = db_user.lang
    data = await state.get_data()

    # ── For channel sources, verify bot is admin ────────────────────────────
    if data.get("src_type") == "channel":
        tag = url if url.startswith("@") or url.lstrip("-").isdigit() else f"@{url}"
        try:
            me = await bot.get_me()
            member = await bot.get_chat_member(chat_id=tag, user_id=me.id)
            if member.status in ("administrator", "creator"):
                await message.answer(t("source_channel_bot_ok", lang, tag=tag))
            else:
                await message.answer(t("source_channel_bot_not_admin", lang, tag=tag))
        except Exception as exc:
            await message.answer(t("source_channel_bot_check_failed", lang, tag=tag, error=str(exc)[:80]))

    await state.set_state(SourceState.add_language)
    await message.answer(t("source_add_language", lang))


@router.message(SourceState.add_language)
async def handle_source_language(message: Message, state: FSMContext, db_user: User):
    await state.update_data(src_lang=message.text.strip().lower()[:5])
    await state.set_state(SourceState.add_filters)
    await message.answer(t("source_add_filters", db_user.lang))


@router.message(SourceState.add_filters)
async def handle_source_filters(message: Message, state: FSMContext, db_user: User):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(src_filters=val)
    await state.set_state(SourceState.add_prompt)
    await message.answer(t("source_add_prompt", db_user.lang))


@router.message(SourceState.add_prompt)
async def handle_source_prompt(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(src_prompt=val)
    await state.set_state(SourceState.add_category)
    lang = db_user.lang
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    kb = build_category_picker_for_source(list(topics), lang)
    await message.answer(t("source_add_category", lang), reply_markup=kb)


@router.callback_query(TypeCategoryCD.filter(F.context == "source_add"))
async def cb_type_category_source(
    callback: CallbackQuery,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    data = await state.get_data()
    if not data.get("src_type"):
        await callback.answer()
        return
    await state.set_state(SourceState.add_type_category)
    await callback.message.answer(t("type_category_prompt", db_user.lang))
    await callback.answer()


@router.message(SourceState.add_type_category)
async def handle_type_category_source(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    lang = db_user.lang
    name = message.text.strip()
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    topic = None
    for tp in topics:
        if tp.name_en.lower() == name.lower() or tp.name_fa == name:
            topic = tp
            break
    if not topic:
        topic = Topic(name_en=name, name_fa=name)
        session.add(topic)
        await session.commit()
        await session.refresh(topic)
    await message.answer(t("category_created", lang, name=name))
    await state.update_data(src_category_id=topic.id, src_target_cids=[])
    await state.set_state(SourceState.add_target_channels)
    ch_result = await session.execute(select(Channel).where(Channel.active == True))
    channels = ch_result.scalars().all()
    if not channels:
        await message.answer(t("no_channels_for_routing", lang))
        await _finalize_source(message, state, db_user, session)
        return
    kb = build_target_channels_picker(list(channels), [], lang)
    await message.answer(t("source_add_target_channels", lang), reply_markup=kb)


@router.callback_query(SourceCategoryCD.filter())
async def cb_source_category_pick(
    callback: CallbackQuery,
    callback_data: SourceCategoryCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    """Store category choice then show target-channels picker."""
    data = await state.get_data()
    if not data.get("src_type"):
        await callback.answer()
        return
    cat_id = callback_data.tid if callback_data.tid != 0 else None
    await state.update_data(src_category_id=cat_id, src_target_cids=[])
    await state.set_state(SourceState.add_target_channels)
    lang = db_user.lang
    result = await session.execute(select(Channel).where(Channel.active == True))
    channels = result.scalars().all()
    if not channels:
        await callback.message.answer(t("no_channels_for_routing", lang))
        await _finalize_source(callback.message, state, db_user, session)
        await callback.answer()
        return
    kb = build_target_channels_picker(list(channels), [], lang)
    await callback.message.answer(t("source_add_target_channels", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(TargetChPickCD.filter())
async def cb_target_channel_pick(
    callback: CallbackQuery,
    callback_data: TargetChPickCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    """Toggle a channel in/out of the routing list; cid=0 confirms and saves."""
    current_state = await state.get_state()
    if current_state != SourceState.add_target_channels:
        await callback.answer()
        return

    data = await state.get_data()
    selected: list = list(data.get("src_target_cids") or [])

    if callback_data.cid == 0:
        await callback.answer()
        await _finalize_source(callback.message, state, db_user, session)
        return

    if callback_data.cid in selected:
        selected.remove(callback_data.cid)
    else:
        selected.append(callback_data.cid)
    await state.update_data(src_target_cids=selected)

    result = await session.execute(select(Channel).where(Channel.active == True))
    channels = result.scalars().all()
    kb = build_target_channels_picker(list(channels), selected, db_user.lang)
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass
    await callback.answer()


async def _finalize_source(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    """Save the fully-configured source to the DB."""
    data = await state.get_data()
    source = Source(
        type=data["src_type"],
        url_or_handle=data["src_url"],
        language=data.get("src_lang", "en"),
        filters=data.get("src_filters", ""),
        custom_prompt=data.get("src_prompt", ""),
        active=True,
        added_by=db_user.chat_id,
        category_id=data.get("src_category_id"),
        target_channel_ids=json.dumps(data.get("src_target_cids") or []),
    )
    session.add(source)
    await session.commit()
    await state.clear()
    await message.answer(t("source_saved", db_user.lang))


@router.callback_query(SourceCRUDCD.filter(F.action == "view"))
async def cb_view_source(callback: CallbackQuery, callback_data: SourceCRUDCD, db_user: User, session: AsyncSession):
    result = await session.execute(select(Source).where(Source.id == callback_data.sid))
    src = result.scalar_one_or_none()
    if not src:
        await callback.answer("Not found", show_alert=True)
        return
    info = f"[{src.type}] {src.url_or_handle}\nLang: {src.language}"
    if src.filters:
        info += f"\nFilters: {src.filters}"
    await callback.answer(info[:200], show_alert=True)


@router.callback_query(SourceCRUDCD.filter(F.action == "delete"))
async def cb_delete_source(callback: CallbackQuery, callback_data: SourceCRUDCD, db_user: User):
    if not db_user:
        await callback.answer()
        return
    kb = build_confirm_delete("source", callback_data.sid, db_user.lang)
    await callback.message.answer(t("confirm_delete", db_user.lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(SourceCRUDCD.filter(F.action == "confirm_delete"))
async def cb_confirm_delete_source(callback: CallbackQuery, callback_data: SourceCRUDCD, db_user: User, session: AsyncSession):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Source).where(Source.id == callback_data.sid))
    src = result.scalar_one_or_none()
    if src:
        src.active = False
        await session.commit()
    await callback.message.edit_text(t("source_deleted", db_user.lang))
    await callback.answer()
