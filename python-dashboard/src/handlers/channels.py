"""Channel management handler — list, add, edit, delete channels, watermarks."""
from __future__ import annotations

import base64
import logging

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Channel, Topic, User
from src.i18n import t
from src.keyboards.settings import (
    ChannelCRUDCD, ChannelCategoryCD, ChannelEditCatCD, ChannelEditFieldCD,
    SettingsCD, TypeCategoryCD, WatermarkCD,
    build_category_picker_for_channel, build_channel_edit_menu,
    build_channels_list, build_confirm_delete, build_edit_channel_category,
    build_watermark_menu,
)

logger = logging.getLogger(__name__)
router = Router()

WATERMARK_MAX_BYTES = 1_000_000   # 1 MB cap on the source PNG


class ChannelState(StatesGroup):
    add_name = State()
    add_tag = State()
    add_signature = State()
    add_first_emoji = State()
    add_mid_emoji = State()
    add_end_emoji = State()
    add_prompt = State()         # optional AI prompt for this channel
    add_category = State()      # waits for ChannelCategoryCD callback
    add_type_category = State()      # user typing a new category name (add flow)
    upload_watermark = State()
    # ── Edit states ──────────────────────────────────────────────────────────
    edit_name = State()
    edit_tag = State()
    edit_signature = State()
    edit_emoji1 = State()
    edit_emoji2 = State()
    edit_emoji3 = State()
    edit_type_category = State()     # user typing a new category name (edit flow)


async def show_channels_menu(callback: CallbackQuery, user: User, session: AsyncSession):
    """Show the channel list with add/edit/delete buttons."""
    result = await session.execute(select(Channel).where(Channel.active == True))
    channels = result.scalars().all()
    lang = user.lang
    text = t("channels_menu", lang)
    if not channels:
        text += "\n\n" + t("no_channels", lang)
    kb = build_channels_list(list(channels), lang)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(SettingsCD.filter(F.action == "channels"))
async def cb_channels_menu(callback: CallbackQuery, db_user: User, session: AsyncSession):
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    await show_channels_menu(callback, db_user, session)


@router.callback_query(SettingsCD.filter(F.action == "add_channel"))
async def cb_add_channel_start(callback: CallbackQuery, state: FSMContext, db_user: User):
    if not db_user:
        await callback.answer()
        return
    await state.clear()
    await state.set_state(ChannelState.add_name)
    await callback.message.answer(t("channel_add_name", db_user.lang))
    await callback.answer()


@router.message(ChannelState.add_name)
async def handle_channel_name(message: Message, state: FSMContext, db_user: User):
    await state.update_data(ch_name=message.text.strip())
    await state.set_state(ChannelState.add_tag)
    await message.answer(t("channel_add_tag", db_user.lang))


@router.message(ChannelState.add_tag)
async def handle_channel_tag(message: Message, state: FSMContext, db_user: User, bot: Bot):
    tag = message.text.strip()
    if not tag.startswith("@"):
        tag = "@" + tag
    await state.update_data(ch_tag=tag)
    lang = db_user.lang

    # ── Verify bot has posting rights in this channel ─────────────────────────
    try:
        me = await bot.get_me()
        member = await bot.get_chat_member(chat_id=tag, user_id=me.id)
        status = member.status  # administrator | creator | member | left | kicked
        if status in ("administrator", "creator"):
            await message.answer(t("channel_bot_admin_ok", lang, tag=tag))
        else:
            await message.answer(t("channel_bot_not_admin", lang, tag=tag))
    except Exception as exc:
        await message.answer(t("channel_bot_check_failed", lang, tag=tag, error=str(exc)[:80]))

    await state.set_state(ChannelState.add_signature)
    await message.answer(t("channel_add_signature", lang))


@router.message(ChannelState.add_signature)
async def handle_channel_signature(message: Message, state: FSMContext, db_user: User):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(ch_sig=val)
    await state.set_state(ChannelState.add_first_emoji)
    await message.answer(t("channel_add_first_emoji", db_user.lang))


@router.message(ChannelState.add_first_emoji)
async def handle_channel_first_emoji(message: Message, state: FSMContext, db_user: User):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(ch_first_emoji=val)
    await state.set_state(ChannelState.add_mid_emoji)
    await message.answer(t("channel_add_mid_emoji", db_user.lang))


@router.message(ChannelState.add_mid_emoji)
async def handle_channel_mid_emoji(message: Message, state: FSMContext, db_user: User):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(ch_mid_emoji=val)
    await state.set_state(ChannelState.add_end_emoji)
    await message.answer(t("channel_add_end_emoji", db_user.lang))


@router.message(ChannelState.add_end_emoji)
async def handle_channel_end_emoji(message: Message, state: FSMContext, db_user: User):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(ch_end_emoji=val)
    await state.set_state(ChannelState.add_prompt)
    await message.answer(t("channel_add_prompt", db_user.lang), parse_mode="HTML")


@router.message(ChannelState.add_prompt)
async def handle_channel_prompt(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    val = "" if message.text.strip() == "/skip" else message.text.strip()
    await state.update_data(ch_prompt=val)
    await state.set_state(ChannelState.add_category)
    lang = db_user.lang
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    kb = build_category_picker_for_channel(list(topics), lang)
    await message.answer(t("channel_add_category", lang), reply_markup=kb)


@router.callback_query(ChannelCategoryCD.filter())
async def cb_channel_category_pick(
    callback: CallbackQuery,
    callback_data: ChannelCategoryCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    """Receive category selection during channel add flow, then save the channel."""
    data = await state.get_data()
    if not data.get("ch_name"):
        await callback.answer()
        return
    lang = db_user.lang
    category_id = callback_data.tid if callback_data.tid != 0 else None

    channel = Channel(
        name=data["ch_name"],
        tag=data["ch_tag"],
        signature=data.get("ch_sig", ""),
        first_emoji=data.get("ch_first_emoji", ""),
        mid_emoji=data.get("ch_mid_emoji", ""),
        end_emoji=data.get("ch_end_emoji", ""),
        custom_prompt=data.get("ch_prompt", ""),
        category_id=category_id,
        active=True,
    )
    session.add(channel)
    await session.commit()
    await state.clear()
    await callback.message.answer(t("channel_saved", lang, name=data["ch_name"]), parse_mode="HTML")
    await callback.answer()


# ── Type-a-category handlers (channel contexts) ───────────────────────────────────

async def _get_or_create_topic(session: AsyncSession, name: str) -> Topic:
    name = name.strip()
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    for tp in topics:
        if tp.name_en.lower() == name.lower() or tp.name_fa == name:
            return tp
    tp = Topic(name_en=name, name_fa=name)
    session.add(tp)
    await session.commit()
    await session.refresh(tp)
    return tp


@router.callback_query(TypeCategoryCD.filter(F.context == "channel_add"))
async def cb_type_category_channel_add(
    callback: CallbackQuery,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(ChannelState.add_type_category)
    await callback.message.answer(t("type_category_prompt", db_user.lang))
    await callback.answer()


@router.message(ChannelState.add_type_category)
async def handle_type_category_channel_add(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    lang = db_user.lang
    data = await state.get_data()
    if not data.get("ch_name"):
        await state.clear()
        return
    name = message.text.strip()
    topic = await _get_or_create_topic(session, name)
    await message.answer(t("category_created", lang, name=name))
    channel = Channel(
        name=data["ch_name"],
        tag=data["ch_tag"],
        signature=data.get("ch_sig", ""),
        first_emoji=data.get("ch_first_emoji", ""),
        mid_emoji=data.get("ch_mid_emoji", ""),
        end_emoji=data.get("ch_end_emoji", ""),
        custom_prompt=data.get("ch_prompt", ""),
        category_id=topic.id,
        active=True,
    )
    session.add(channel)
    await session.commit()
    await state.clear()
    await message.answer(t("channel_saved", lang, name=data["ch_name"]), parse_mode="HTML")


@router.callback_query(TypeCategoryCD.filter(F.context == "channel_edit"))
async def cb_type_category_channel_edit(
    callback: CallbackQuery,
    callback_data: TypeCategoryCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(edit_channel_id=callback_data.ref_id)
    await state.set_state(ChannelState.edit_type_category)
    await callback.message.answer(t("type_category_prompt", db_user.lang))
    await callback.answer()


@router.message(ChannelState.edit_type_category)
async def handle_type_category_channel_edit(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    lang = db_user.lang
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    name = message.text.strip()
    topic = await _get_or_create_topic(session, name)
    await message.answer(t("category_created", lang, name=name))
    result = await session.execute(select(Channel).where(Channel.id == cid))
    ch = result.scalar_one_or_none()
    if ch:
        ch.category_id = topic.id
        await session.commit()
        await state.clear()
        await _show_edit_menu_after_save(message, ch, session, lang)
    else:
        await state.clear()


# ── Channel edit ───────────────────────────────────────────────────────────────

@router.callback_query(ChannelCRUDCD.filter(F.action == "edit"))
async def cb_channel_edit(
    callback: CallbackQuery,
    callback_data: ChannelCRUDCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    """Show the edit menu for a channel."""
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    await state.clear()
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Not found", show_alert=True)
        return
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    lang = db_user.lang
    text = t("channel_edit_menu", lang, name=ch.name)
    kb = build_channel_edit_menu(ch, list(topics), lang)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(ChannelEditFieldCD.filter())
async def cb_edit_field_start(
    callback: CallbackQuery,
    callback_data: ChannelEditFieldCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    """Begin editing a specific field of a channel."""
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    field = callback_data.field
    cid = callback_data.cid

    await state.update_data(edit_channel_id=cid)

    field_state_map = {
        "name":     (ChannelState.edit_name,      "channel_edit_field_name"),
        "tag":      (ChannelState.edit_tag,        "channel_edit_field_tag"),
        "sig":      (ChannelState.edit_signature,  "channel_edit_field_sig"),
        "emoji1":   (ChannelState.edit_emoji1,     "channel_edit_field_emoji"),
        "emoji2":   (ChannelState.edit_emoji2,     "channel_edit_field_emoji"),
        "emoji3":   (ChannelState.edit_emoji3,     "channel_edit_field_emoji"),
    }

    if field == "category":
        result = await session.execute(select(Topic))
        topics = result.scalars().all()
        kb = build_edit_channel_category(list(topics), cid, lang)
        await callback.message.answer(t("channel_edit_select_category", lang), reply_markup=kb)
        await callback.answer()
        return

    if field not in field_state_map:
        await callback.answer()
        return

    fsm_state, prompt_key = field_state_map[field]
    await state.set_state(fsm_state)
    await callback.message.answer(t(prompt_key, lang))
    await callback.answer()


async def _save_channel_field(session, cid, field, value):
    result = await session.execute(select(Channel).where(Channel.id == cid))
    ch = result.scalar_one_or_none()
    if not ch:
        return None
    if field == "name":
        ch.name = value
    elif field == "tag":
        if not value.startswith("@"):
            value = "@" + value
        ch.tag = value
    elif field == "sig":
        ch.signature = "" if value == "/skip" else value
    elif field in ("emoji1", "emoji2", "emoji3"):
        v = "" if value == "/skip" else value
        if field == "emoji1":
            ch.first_emoji = v
        elif field == "emoji2":
            ch.mid_emoji = v
        else:
            ch.end_emoji = v
    await session.commit()
    return ch


async def _show_edit_menu_after_save(message: Message, ch: Channel, session: AsyncSession, lang: str):
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    text = t("channel_edit_menu", lang, name=ch.name)
    kb = build_channel_edit_menu(ch, list(topics), lang)
    await message.answer(t("channel_edit_saved", lang))
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(ChannelState.edit_name)
async def handle_edit_name(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "name", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.message(ChannelState.edit_tag)
async def handle_edit_tag(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "tag", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.message(ChannelState.edit_signature)
async def handle_edit_sig(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "sig", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.message(ChannelState.edit_emoji1)
async def handle_edit_emoji1(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "emoji1", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.message(ChannelState.edit_emoji2)
async def handle_edit_emoji2(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "emoji2", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.message(ChannelState.edit_emoji3)
async def handle_edit_emoji3(message: Message, state: FSMContext, db_user: User, session: AsyncSession):
    data = await state.get_data()
    cid = data.get("edit_channel_id")
    ch = await _save_channel_field(session, cid, "emoji3", message.text.strip())
    await state.clear()
    if ch:
        await _show_edit_menu_after_save(message, ch, session, db_user.lang)


@router.callback_query(ChannelEditCatCD.filter())
async def cb_edit_channel_category(
    callback: CallbackQuery,
    callback_data: ChannelEditCatCD,
    db_user: User,
    session: AsyncSession,
):
    """Save a new category for a channel during editing."""
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Not found", show_alert=True)
        return
    ch.category_id = callback_data.tid if callback_data.tid != 0 else None
    await session.commit()
    lang = db_user.lang
    await callback.answer(t("channel_edit_saved", lang))
    await _show_edit_menu_after_save(callback.message, ch, session, lang)


@router.callback_query(ChannelCRUDCD.filter(F.action == "delete"))
async def cb_delete_channel(callback: CallbackQuery, callback_data: ChannelCRUDCD, db_user: User):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    kb = build_confirm_delete("channel", callback_data.cid, lang)
    await callback.message.answer(t("confirm_delete", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(ChannelCRUDCD.filter(F.action == "confirm_delete"))
async def cb_confirm_delete_channel(
    callback: CallbackQuery,
    callback_data: ChannelCRUDCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if ch:
        ch.active = False
        await session.commit()
    await callback.message.edit_text(t("channel_deleted", db_user.lang))
    await callback.answer()


# ── Watermark UI ──────────────────────────────────────────────────────────────

POS_LABELS = {"TL": "Top-Left", "TR": "Top-Right", "BL": "Bottom-Left", "BR": "Bottom-Right", "C": "Center"}


def _watermark_status_text(channel: Channel, lang: str) -> str:
    if not channel.watermark_data:
        status = t("wm_status_none", lang)
    elif channel.watermark_enabled:
        status = t("wm_status_on", lang)
    else:
        status = t("wm_status_off", lang)
    pos_code = channel.watermark_pos or "BR"
    return t("wm_menu_title", lang, name=channel.name,
             status=status, pos=POS_LABELS.get(pos_code, pos_code))


async def _show_watermark_menu(target, channel: Channel, lang: str):
    """Render the watermark menu, edit-in-place when possible."""
    text = _watermark_status_text(channel, lang)
    kb = build_watermark_menu(channel, lang)
    if isinstance(target, CallbackQuery):
        try:
            await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except Exception:
            await target.message.answer(text, reply_markup=kb, parse_mode="HTML")
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


@router.callback_query(WatermarkCD.filter(F.action == "menu"))
async def cb_watermark_menu(
    callback: CallbackQuery,
    callback_data: WatermarkCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Channel not found", show_alert=True)
        return
    await _show_watermark_menu(callback, ch, db_user.lang)
    await callback.answer()


@router.callback_query(WatermarkCD.filter(F.action == "upload"))
async def cb_watermark_upload(
    callback: CallbackQuery,
    callback_data: WatermarkCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.clear()
    await state.update_data(wm_cid=callback_data.cid)
    await state.set_state(ChannelState.upload_watermark)
    await callback.message.answer(t("wm_send_png", db_user.lang))
    await callback.answer()


@router.message(ChannelState.upload_watermark)
async def handle_watermark_image(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    lang = db_user.lang if db_user else "fa"
    data = await state.get_data()
    cid = data.get("wm_cid")
    if not cid:
        await state.clear()
        return

    # Accept either photo (compressed) or document (uncompressed PNG)
    file_id = None
    if message.document and (message.document.mime_type or "").startswith("image/"):
        if message.document.file_size and message.document.file_size > WATERMARK_MAX_BYTES:
            await message.answer(t("wm_too_large", lang))
            return
        file_id = message.document.file_id
    elif message.photo:
        file_id = message.photo[-1].file_id
    else:
        await message.answer(t("wm_invalid", lang))
        return

    try:
        tg_file = await bot.get_file(file_id)
        buf = await bot.download_file(tg_file.file_path)
        raw = buf.read()
    except Exception as exc:
        logger.warning("watermark download failed: %s", exc)
        await message.answer(t("wm_invalid", lang))
        return

    if not raw or len(raw) > WATERMARK_MAX_BYTES:
        await message.answer(t("wm_too_large", lang))
        return

    encoded = base64.b64encode(raw).decode("ascii")

    result = await session.execute(select(Channel).where(Channel.id == cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await state.clear()
        await message.answer("Channel not found.")
        return

    ch.watermark_data = encoded
    ch.watermark_enabled = True   # auto-enable on first upload
    if not ch.watermark_pos:
        ch.watermark_pos = "BR"
    await session.commit()
    await state.clear()

    await message.answer(t("wm_saved", lang))
    await _show_watermark_menu(message, ch, lang)


@router.callback_query(WatermarkCD.filter(F.action == "toggle"))
async def cb_watermark_toggle(
    callback: CallbackQuery,
    callback_data: WatermarkCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Channel not found", show_alert=True)
        return
    if not ch.watermark_data:
        await callback.answer(t("wm_status_none", db_user.lang), show_alert=True)
        return
    ch.watermark_enabled = not ch.watermark_enabled
    await session.commit()
    await callback.answer(
        t("wm_toggled_on" if ch.watermark_enabled else "wm_toggled_off", db_user.lang),
        show_alert=False,
    )
    await _show_watermark_menu(callback, ch, db_user.lang)


@router.callback_query(WatermarkCD.filter(F.action == "remove"))
async def cb_watermark_remove(
    callback: CallbackQuery,
    callback_data: WatermarkCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Channel not found", show_alert=True)
        return
    ch.watermark_data = None
    ch.watermark_enabled = False
    await session.commit()
    await callback.answer(t("wm_removed", db_user.lang))
    await _show_watermark_menu(callback, ch, db_user.lang)


@router.callback_query(WatermarkCD.filter(F.action == "pos"))
async def cb_watermark_pos(
    callback: CallbackQuery,
    callback_data: WatermarkCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user or not db_user.has_permission("channels"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    pos = callback_data.val
    if pos not in {"TL", "TR", "BL", "BR", "C"}:
        await callback.answer()
        return
    result = await session.execute(select(Channel).where(Channel.id == callback_data.cid))
    ch = result.scalar_one_or_none()
    if not ch:
        await callback.answer("Channel not found", show_alert=True)
        return
    ch.watermark_pos = pos
    await session.commit()
    await callback.answer(
        t("wm_pos_updated", db_user.lang, pos=POS_LABELS.get(pos, pos)),
    )
    await _show_watermark_menu(callback, ch, db_user.lang)
