"""Review workflow handler — source/topic selection → review card → all actions."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from datetime import datetime
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile, CallbackQuery, Message,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import (
    AsyncSessionLocal, Channel, Item, Setting, Source, Topic, User,
    get_setting, log_event,
)
from src.i18n import t
from src.keyboards.review import (
    CategoryPickCD, ChannelPickCD, ReviewActionCD, RewriteTypeCD,
    ScreenshotPickCD, SourceTypeCD, TopicCD,
    build_category_picker, build_channel_picker, build_no_items_keyboard,
    build_review_keyboard, build_rewrite_keyboard, build_translate_confirm_keyboard,
    build_screenshot_channel_picker, build_source_type_keyboard,
    build_topic_keyboard,
)

logger = logging.getLogger(__name__)
router = Router()


class ReviewState(StatesGroup):
    source_filter = State()
    topic_filter = State()
    viewing = State()
    custom_rewrite_prompt = State()
    custom_text = State()
    awaiting_channel_for_custom = State()


# ── Helpers ────────────────────────────────────────────────────────────────────

def format_review_caption(item: Item, lang: str) -> str:
    """Build the caption shown under a review card."""
    text = item.title or item.text or "(no text)"
    if item.title and item.text and item.title != item.text:
        text = f"<b>{item.title}</b>\n\n{item.text}"
    source = item.source_label or "Unknown"
    ts = ""
    if item.published_at:
        try:
            dt = datetime.fromisoformat(item.published_at.replace("Z", "+00:00"))
            ts = dt.strftime("%H:%M")
        except Exception:
            ts = item.published_at[:16]
    parts = [text, f"\n{t('review_source', lang, source=source)}"]
    if ts:
        parts.append(t("review_time", lang, time=ts))
    return "\n".join(parts)


def format_post_text(item: Item, channel: Channel) -> str:
    """Format final publish text with channel emojis + signature."""
    body = item.text or item.title or ""
    if not body.strip():
        return ""

    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    if not paragraphs:
        return ""

    mid = (channel.mid_emoji + " ") if channel.mid_emoji else ""
    formatted_paragraphs = [f"{mid}{p}" if mid else p for p in paragraphs]

    has_sep_title = (
        item.title and item.text
        and item.title.strip() != item.text.strip()
        and item.title.strip() not in item.text.strip()
    )

    lines = []
    if has_sep_title:
        title_line = f"<b>{item.title}</b>"
        if channel.first_emoji:
            title_line = f"{channel.first_emoji} {title_line}"
        lines.append(title_line)
        lines.append("\n\n".join(formatted_paragraphs))
    else:
        body_block = "\n\n".join(formatted_paragraphs)
        if channel.first_emoji:
            body_block = f"{channel.first_emoji} {body_block}"
        lines.append(body_block)

    if channel.end_emoji:
        lines[-1] = lines[-1].rstrip() + f"\n{channel.end_emoji}"

    if channel.signature:
        lines.append(channel.signature)

    return "\n\n".join(p for p in lines if p)


async def get_next_item(session: AsyncSession, source_filter: str, topic_filter: int) -> Optional[Item]:
    """Fetch the newest pending item matching the filters (newest-first per spec)."""
    query = select(Item).where(Item.status == "pending")
    if source_filter and source_filter != "all":
        query = query.where(Item.source_type == source_filter)
    if topic_filter and topic_filter != 0:
        query = query.where(Item.topic_ids.contains(f"|{topic_filter}|"))
    query = query.order_by(Item.fetched_at.desc()).limit(1)
    result = await session.execute(query)
    return result.scalar_one_or_none()


_SOURCE_ICONS = {"twitter": "🐦", "website": "🌐", "channel": "📡", "all": "🗂"}


async def _send_review_card(
    bot: Bot,
    chat_id: int,
    item: Item,
    user: User,
    msg_to_edit: Optional[Message] = None,
    source_filter: str = "all",
    topic_filter: int = 0,
) -> Optional[Message]:
    """Send or edit the review card for the given item."""
    lang = user.lang
    caption = format_review_caption(item, lang)

    # Prepend a small filter indicator so users know what's active
    icon = _SOURCE_ICONS.get(item.source_type, "📰")
    src_label = item.source_type.upper() if source_filter != "all" else "ALL"
    filter_line = f"<code>🔍 {src_label}</code>"
    caption = f"{filter_line}\n{caption}"

    kb = build_review_keyboard(item.id, item.source_type, lang)

    sent = None
    if item.media_url:
        if msg_to_edit:
            try:
                await msg_to_edit.delete()
            except Exception:
                pass
        try:
            sent = await bot.send_photo(chat_id, photo=item.media_url, caption=caption, reply_markup=kb, parse_mode="HTML")
        except Exception:
            sent = await bot.send_message(chat_id, caption, reply_markup=kb, parse_mode="HTML")
    else:
        if msg_to_edit:
            try:
                await msg_to_edit.edit_text(caption, reply_markup=kb, parse_mode="HTML")
                sent = msg_to_edit
            except Exception:
                sent = await bot.send_message(chat_id, caption, reply_markup=kb, parse_mode="HTML")
        else:
            sent = await bot.send_message(chat_id, caption, reply_markup=kb, parse_mode="HTML")
    return sent


async def _advance_to_next(
    bot: Bot,
    chat_id: int,
    user: User,
    session: AsyncSession,
    state: FSMContext,
    msg_to_edit: Optional[Message] = None,
):
    """Load the next pending item and show it, or show 'no items'."""
    data = await state.get_data()
    src_filter = data.get("source_filter", "all")
    tp_filter = int(data.get("topic_filter", 0))
    lang = user.lang

    item = await get_next_item(session, src_filter, tp_filter)

    # ── Auto-process: rewrite (source prompt) then translate to Persian ──────────
    if item:
        try:
            from src.ai import process_item_text, _is_persian
            auto_fa = (await get_setting(session, "auto_translate_fa", "")).strip()
            already_persian = _is_persian(item.text or "")
            needs_processing = (not item.ai_processed) or (auto_fa == "1" and not already_persian)

            if needs_processing:
                src_prompt: str | None = None
                if not item.ai_processed and item.source_id:
                    src_res = await session.execute(select(Source).where(Source.id == item.source_id))
                    src_obj = src_res.scalar_one_or_none()
                    if src_obj and (src_obj.custom_prompt or "").strip():
                        src_prompt = src_obj.custom_prompt.strip()

                new_title, new_text, changed = await process_item_text(
                    item.title or "", item.text or "", src_prompt, session
                )
                if changed:
                    item.text = new_text
                    if new_title and new_title != (item.title or ""):
                        item.title = new_title
                    item.ai_processed = True
                    await session.commit()
        except Exception as _pe:
            logger.warning("review auto-process failed: %s", _pe)

    if not item:
        src_disp = src_filter.upper() if src_filter != "all" else t("btn_all_sources", lang)
        text = t("no_items", lang) + f"\n\n<code>🔍 {src_disp}</code>"
        kb = build_no_items_keyboard(lang)
        if msg_to_edit:
            try:
                await msg_to_edit.edit_text(text, reply_markup=kb)
            except Exception:
                try:
                    await msg_to_edit.delete()
                except Exception:
                    pass
                await bot.send_message(chat_id, text, reply_markup=kb)
        else:
            await bot.send_message(chat_id, text, reply_markup=kb)
        await state.set_state(ReviewState.source_filter)
        return

    sent = await _send_review_card(bot, chat_id, item, user, msg_to_edit, source_filter=src_filter, topic_filter=tp_filter)
    await state.set_state(ReviewState.viewing)
    if sent:
        await state.update_data(current_msg_id=sent.message_id)


# ── Step 1: Source type selector ───────────────────────────────────────────────

async def show_source_selector(callback: CallbackQuery, user: User, state: FSMContext):
    """Show source type selector after clicking Review."""
    await state.clear()
    await state.set_state(ReviewState.source_filter)
    lang = user.lang
    kb = build_source_type_keyboard(lang)
    try:
        await callback.message.edit_text(t("select_source_type", lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_source_type", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(SourceTypeCD.filter())
async def cb_source_type(
    callback: CallbackQuery,
    callback_data: SourceTypeCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user or not db_user.has_permission("review"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return

    stype = callback_data.stype

    if stype == "__recheck__":
        data = await state.get_data()
        stype = data.get("source_filter", "all")
        tp = int(data.get("topic_filter", 0))
        await callback.answer()
        await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)
        return

    await state.update_data(source_filter=stype)
    await state.set_state(ReviewState.topic_filter)
    lang = db_user.lang

    result = await session.execute(select(Topic))
    topics = result.scalars().all()

    kb = build_topic_keyboard(topics, lang)
    try:
        await callback.message.edit_text(t("select_topic", lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_topic", lang), reply_markup=kb)
    await callback.answer()


# ── Step 2: Topic selector ─────────────────────────────────────────────────────

@router.callback_query(TopicCD.filter())
async def cb_topic_pick(
    callback: CallbackQuery,
    callback_data: TopicCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user or not db_user.has_permission("review"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return

    await state.update_data(topic_filter=callback_data.tid)
    await state.set_state(ReviewState.viewing)
    await callback.answer()
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


# ── Step 3: Review card actions ────────────────────────────────────────────────

@router.callback_query(ReviewActionCD.filter(F.action == "rj"))
async def cb_reject(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if item:
        item.status = "rejected"
        item.reviewed_by = db_user.chat_id
        await session.commit()
        log_ch = await get_setting(session, "log_channel_id")
        await log_event(session, db_user.chat_id, db_user.username, "Rejected", item.url or item.title or "", bot, log_ch or None)

    await callback.answer("❌")
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


@router.callback_query(ReviewActionCD.filter(F.action == "sl"))
async def cb_source_link(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    session: AsyncSession,
    db_user: User,
):
    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    lang = db_user.lang if db_user else "fa"
    url = item.url if item else "N/A"
    await callback.answer(url[:200] if url else "No URL", show_alert=True)


@router.callback_query(ReviewActionCD.filter(F.action == "ig"))
async def cb_ignore_source(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Blacklist Twitter source handle."""
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    lang = db_user.lang

    handle = ""
    if item and item.source_type == "twitter":
        handle = item.source_label or ""
        if handle:
            raw = await get_setting(session, "twitter_blacklist", "[]")
            try:
                blacklist = json.loads(raw)
            except Exception:
                blacklist = []
            if handle not in blacklist:
                blacklist.append(handle)
                from src.db import set_setting
                await set_setting(session, "twitter_blacklist", json.dumps(blacklist))
        if item:
            item.status = "rejected"
            await session.commit()
        log_ch = await get_setting(session, "log_channel_id")
        await log_event(session, db_user.chat_id, db_user.username, f"Ignored source → {handle}", "", bot, log_ch or None)

    await callback.answer(t("source_ignored", lang, handle=handle or "source"), show_alert=True)
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


def _build_screenshot_caption(item: Item, lang: str) -> str:
    """Build the caption shown beneath a screenshot preview / publication."""
    text_part = (item.title or "").strip()
    if item.text and item.text != item.title:
        text_part += "\n\n" + item.text
    src_lbl = (item.source_label or "Source").strip()
    base = text_part[:900].strip()
    link = f"\n\n<a href='{item.url}'>{src_lbl}</a>" if item.url else ""
    return (base + link).strip()


@router.callback_query(ReviewActionCD.filter(F.action == "sc"))
async def cb_screenshot(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Capture a screenshot of the original source and offer publishing to a channel.

    Flow: fetch via mShots (lightweight, no Playwright) → send the photo to
    the user privately with a caption → attach a channel picker so the
    user can publish the screenshot+caption to one of their channels.
    Falls back to a Telegram link-preview message when mShots can't
    render the URL.
    """
    lang = db_user.lang if db_user else "fa"
    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if not item or not item.url:
        await callback.answer(t("screenshot_no_url", lang), show_alert=True)
        return

    await callback.answer(t("screenshot_capturing", lang, url=item.url[:80]), show_alert=False)
    progress_msg = await callback.message.answer(t("screenshot_capturing", lang, url=item.url[:80]), parse_mode="HTML")

    from src.watermark import fetch_screenshot_bytes
    shot = await fetch_screenshot_bytes(item.url)

    caption = _build_screenshot_caption(item, lang)

    # Try to delete the "capturing" placeholder regardless of outcome
    try:
        await progress_msg.delete()
    except Exception:
        pass

    if not shot:
        # Lightweight fallback: link-preview card. No publishing flow here.
        try:
            await bot.send_message(
                callback.from_user.id,
                f"{caption}\n\n{item.url}",
                parse_mode="HTML",
                disable_web_page_preview=False,
            )
        except Exception as exc:
            logger.warning("screenshot fallback send failed: %s", exc)
            await callback.message.answer(t("screenshot_failed", lang))
        return

    # Send the screenshot privately to the reviewer; capture file_id for reuse.
    try:
        sent = await bot.send_photo(
            callback.from_user.id,
            photo=BufferedInputFile(shot, filename="screenshot.jpg"),
            caption=caption[:1024],
            parse_mode="HTML",
        )
    except Exception as exc:
        logger.warning("screenshot preview send failed: %s", exc)
        await callback.message.answer(t("screenshot_failed", lang))
        return

    file_id = sent.photo[-1].file_id if sent and sent.photo else None
    if not file_id:
        return

    # Stash the file_id in FSM so the publish handler can reuse it without
    # re-fetching from mShots or re-uploading the JPEG bytes.
    await state.update_data(scshot_file_id=file_id, scshot_iid=item.id)

    # Show channel picker beneath the screenshot.
    channels = await _get_user_channels(db_user, session)
    if not channels:
        await callback.message.answer(t("no_channels_configured", lang))
        return
    kb = build_screenshot_channel_picker(channels, item_id=item.id, lang=lang)
    await callback.message.answer(t("screenshot_pick_channel", lang), reply_markup=kb, parse_mode="HTML")


@router.callback_query(ScreenshotPickCD.filter())
async def cb_screenshot_publish(
    callback: CallbackQuery,
    callback_data: ScreenshotPickCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Publish the previously-captured screenshot + caption to selected channel(s)."""
    if not db_user:
        await callback.answer()
        return

    lang = db_user.lang
    data = await state.get_data()
    file_id = data.get("scshot_file_id")
    stashed_iid = data.get("scshot_iid")

    # Load item — prefer FSM-stashed id, fall back to callback data
    target_iid = stashed_iid or callback_data.iid
    result = await session.execute(select(Item).where(Item.id == target_iid))
    item = result.scalar_one_or_none()
    if not item:
        await callback.answer("Item not found", show_alert=True)
        return

    channels = await _get_user_channels(db_user, session)
    if callback_data.cid == 0:
        target_channels = channels
    else:
        target_channels = [c for c in channels if c.id == callback_data.cid]
    if not target_channels:
        await callback.answer(t("no_channels_configured", lang), show_alert=True)
        return

    caption = _build_screenshot_caption(item, lang)

    # If we lost the file_id (FSM cleared, restart, etc.), re-fetch the screenshot.
    if not file_id:
        from src.watermark import fetch_screenshot_bytes
        shot = await fetch_screenshot_bytes(item.url)
        if not shot:
            await callback.message.answer(t("screenshot_pub_failed", lang))
            return
        # Upload once to get a reusable file_id
        try:
            primer = await bot.send_photo(
                callback.from_user.id,
                photo=BufferedInputFile(shot, filename="screenshot.jpg"),
                caption=caption[:1024],
                parse_mode="HTML",
            )
            file_id = primer.photo[-1].file_id if primer and primer.photo else None
        except Exception as exc:
            logger.warning("screenshot re-upload failed: %s", exc)
            await callback.message.answer(t("screenshot_pub_failed", lang))
            return
    if not file_id:
        await callback.message.answer(t("screenshot_pub_failed", lang))
        return

    links = []
    for channel in target_channels:
        ch_caption = format_post_text(item, channel)
        try:
            sent = await bot.send_photo(
                channel.tag,
                photo=file_id,
                caption=ch_caption[:1024],
                parse_mode="HTML",
            )
            if sent:
                tag = channel.tag.lstrip("@")
                links.append(f"<a href='https://t.me/{tag}/{sent.message_id}'>{channel.name}</a>")
        except Exception as exc:
            logger.warning("screenshot publish to %s failed: %s", channel.tag, exc)

    if not links:
        await callback.answer(t("screenshot_pub_failed", lang), show_alert=True)
        return

    item.status = "published"
    item.reviewed_by = db_user.chat_id
    await session.commit()

    log_ch = await get_setting(session, "log_channel_id")
    ch_names = ", ".join(c.tag for c in target_channels)
    await log_event(session, db_user.chat_id, db_user.username,
                    f"Screenshot published → {ch_names}", item.url or "", bot, log_ch or None)

    result_text = t("screenshot_published", lang) + "\n" + "\n".join(links)
    try:
        await callback.message.edit_text(result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML")
    except Exception:
        await callback.message.answer(result_text, parse_mode="HTML")

    await state.update_data(scshot_file_id=None, scshot_iid=None)
    await callback.answer()
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


@router.callback_query(ReviewActionCD.filter(F.action == "back_review"))
async def cb_back_to_review(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Re-show the review card after cancelling a sub-menu."""
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if not item:
        await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)
        return
    await callback.answer()
    await _send_review_card(bot, callback.from_user.id, item, db_user, callback.message)
    await state.set_state(ReviewState.viewing)


# ── Translate to Persian ──────────────────────────────────────────────────────

PERSIAN_TRANSLATE_PROMPT = (
    "این متن خبری را به فارسی روان ترجمه کن. "
    "فقط متن ترجمه‌شده را برگردان، هیچ توضیح اضافه‌ای ندهی."
)


@router.callback_query(ReviewActionCD.filter(F.action == "tr"))
async def cb_translate_persian(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Translate the item text to Persian in-place, then re-show the review card."""
    if not db_user:
        await callback.answer()
        return
    await callback.answer(t("translating", db_user.lang))

    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if not item:
        return

    try:
        translated = await _ai_rewrite(
            item.title or "",
            item.text or "",
            "custom",
            db_user,
            session,
            custom_prompt=PERSIAN_TRANSLATE_PROMPT,
        )
        item.text = translated
        item.ai_processed = True
        await session.commit()
    except Exception as e:
        await callback.message.answer(t("rewrite_error", db_user.lang, error=str(e)))
        return

    data = await state.get_data()
    await _send_review_card(
        bot, callback.from_user.id, item, db_user, callback.message,
        source_filter=data.get("source_filter", "all"),
        topic_filter=int(data.get("topic_filter", 0)),
    )
    await state.set_state(ReviewState.viewing)


# ── AI Rewrite ─────────────────────────────────────────────────────────────────

@router.callback_query(ReviewActionCD.filter(F.action == "rw"))
async def cb_rewrite_menu(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    kb = build_rewrite_keyboard(callback_data.iid, lang)
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(RewriteTypeCD.filter(F.rtype == "ol"))
async def cb_rewrite_oneliner(
    callback: CallbackQuery,
    callback_data: RewriteTypeCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """One-liner: condense to 1 sentence → publish immediately to all user's channels, no media, no channel picker."""
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang

    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if not item:
        await callback.answer()
        return

    # Spec: "publish immediately, no media, no channel picker" → fail fast if no channels
    channels = await _get_user_channels(db_user, session)
    if not channels:
        await callback.answer(t("no_channels_configured", lang), show_alert=True)
        return

    await callback.answer(t("rewriting", lang))

    try:
        rewritten = await _ai_rewrite(item.title or "", item.text or "", "oneliner", db_user, session)
        item.text = rewritten
        await session.commit()
    except Exception as e:
        await callback.message.answer(t("rewrite_error", lang, error=str(e)))
        return

    links = await _publish_to_channels(bot, item, channels, no_media=True, session=session)
    item.status = "published"
    item.reviewed_by = db_user.chat_id
    await session.commit()

    log_ch = await get_setting(session, "log_channel_id")
    ch_names = ", ".join(c.tag for c in channels)
    await log_event(session, db_user.chat_id, db_user.username, f"One-liner published → {ch_names}", item.title or "", bot, log_ch or None)

    result_text = "\n".join(links) if links else t("published_all", lang, count=len(channels))
    try:
        await callback.message.edit_text(result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML")
    except Exception:
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(result_text, parse_mode="HTML")
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state)


@router.callback_query(RewriteTypeCD.filter(F.rtype == "fo"))
async def cb_rewrite_formal(
    callback: CallbackQuery,
    callback_data: RewriteTypeCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    """Formal rewrite → edit item → re-show review card."""
    if not db_user:
        await callback.answer()
        return
    await callback.answer(t("rewriting", db_user.lang))

    result = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = result.scalar_one_or_none()
    if not item:
        return

    try:
        rewritten = await _ai_rewrite(item.title or "", item.text or "", "formal", db_user, session)
        item.text = rewritten
        await session.commit()
    except Exception as e:
        await callback.message.answer(t("rewrite_error", db_user.lang, error=str(e)))
        return

    data2 = await state.get_data()
    await _send_review_card(
        bot, callback.from_user.id, item, db_user, callback.message,
        source_filter=data2.get("source_filter", "all"),
        topic_filter=int(data2.get("topic_filter", 0)),
    )
    await state.set_state(ReviewState.viewing)


@router.callback_query(RewriteTypeCD.filter(F.rtype == "cu"))
async def cb_rewrite_custom_start(
    callback: CallbackQuery,
    callback_data: RewriteTypeCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(rewrite_item_id=callback_data.iid)
    await state.set_state(ReviewState.custom_rewrite_prompt)
    lang = db_user.lang
    await callback.message.answer(t("enter_rewrite_prompt", lang))
    await callback.answer()


@router.message(ReviewState.custom_rewrite_prompt)
async def handle_custom_rewrite_prompt(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user:
        return
    lang = db_user.lang
    data = await state.get_data()
    item_id = data.get("rewrite_item_id")

    result = await session.execute(select(Item).where(Item.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        await message.answer("Item not found.")
        return

    await message.answer(t("rewriting", lang))
    try:
        rewritten = await _ai_rewrite(item.title or "", item.text or "", "custom", db_user, session, custom_prompt=message.text)
        item.text = rewritten
        await session.commit()
    except Exception as e:
        await message.answer(t("rewrite_error", lang, error=str(e)))
        return

    data2 = await state.get_data()
    await state.set_state(ReviewState.viewing)
    await _send_review_card(
        bot, message.from_user.id, item, db_user,
        source_filter=data2.get("source_filter", "all"),
        topic_filter=int(data2.get("topic_filter", 0)),
    )


async def _ai_rewrite(title: str, text: str, mode: str, user: User, session: AsyncSession, custom_prompt: str = "") -> str:
    """Call Groq to rewrite text. Returns rewritten text.

    Falls back to the deployed Railway endpoint when Groq is blocked from this
    network (403 / Access denied) — Railway's datacenter has unrestricted access.
    """
    import groq as groq_sdk

    if mode == "oneliner":
        prompt = (
            "Condense this news item into a single clear sentence. "
            "Format: 'Source: One sentence summary.' Return only the sentence, nothing else."
        )
    elif mode == "formal":
        prompt = "Rewrite this news article in a formal, professional journalistic tone. Keep all key facts."
    else:
        prompt = custom_prompt or "Rewrite this article clearly and concisely."

    src_prompt = await get_setting(session, f"source_prompt_{user.chat_id}", "")
    if src_prompt:
        prompt = src_prompt + "\n\n" + prompt

    # Prepend global master_prompt (AI Memory) if set
    master = (await get_setting(session, "master_prompt", "")).strip()
    full_prompt = f"{master}\n\n---\n\n{prompt}" if master else prompt

    model = await get_setting(session, "translation_model", "llama-3.1-8b-instant")
    groq_key = await get_setting(session, "groq_api_key") or os.getenv("GROQ_API_KEY", "")

    # Path A: try Groq directly first (fastest, 1 hop)
    if groq_key:
        try:
            client = groq_sdk.AsyncGroq(api_key=groq_key)
            resp = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": full_prompt},
                    {"role": "user", "content": f"Title: {title}\n\nText: {text}"},
                ],
                max_tokens=800,
                temperature=0.3,
            )
            out = resp.choices[0].message.content or ""
            if out.strip():
                return out
        except Exception as e:
            err = str(e).lower()
            blocked = "403" in err or "access denied" in err or "forbidden" in err
            if not blocked:
                raise
            logger.warning("Groq blocked locally, falling back to proxy: %s", e)

    # Path B: fall back to the deployed Railway endpoint (unblocked)
    return await _ai_rewrite_via_proxy(title, text, full_prompt, model)


async def _ai_rewrite_via_proxy(title: str, text: str, user_prompt: str, model: str) -> str:
    """POST to the deployed FastAPI /api/rewrite endpoint as a Groq-block fallback."""
    import httpx
    proxy_url = os.getenv(
        "REWRITE_PROXY_URL",
        "https://iran-news-dashboard-production.up.railway.app/api/rewrite",
    )
    payload = {
        "title": title or "",
        "description": text or "",
        "userPrompt": user_prompt,
        "model": model,
    }
    async with httpx.AsyncClient(timeout=90) as client:
        r = await client.post(proxy_url, json=payload)
        if r.status_code != 200:
            raise RuntimeError(f"Rewrite proxy {r.status_code}: {r.text[:200]}")
        data = r.json()
        # /api/rewrite returns {"title": ..., "description": ...}
        out = (data.get("description") or "").strip()
        if not out:
            out = (data.get("title") or "").strip()
        if not out:
            raise RuntimeError("Rewrite proxy returned empty content")
        return out


# ── Custom text ────────────────────────────────────────────────────────────────

@router.callback_query(ReviewActionCD.filter(F.action == "ct"))
async def cb_custom_text_start(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(custom_text_item_id=callback_data.iid)
    await state.set_state(ReviewState.custom_text)
    await callback.message.answer(t("enter_custom_text", db_user.lang))
    await callback.answer()


@router.message(ReviewState.custom_text)
async def handle_custom_text(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        return
    data = await state.get_data()
    item_id = data.get("custom_text_item_id")

    result = await session.execute(select(Item).where(Item.id == item_id))
    item = result.scalar_one_or_none()
    if item:
        item.text = message.text
        item.title = ""
        await session.commit()

    await state.update_data(custom_text_item_id=None)
    await state.set_state(ReviewState.viewing)
    await show_channel_picker_for_item(message, db_user, session, item_id, no_media=False)


# ── Approve ────────────────────────────────────────────────────────────────────

@router.callback_query(ReviewActionCD.filter(F.action == "ap"))
async def cb_approve(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang

    # ── Check for source-level auto-routing ───────────────────────────────────
    item_res = await session.execute(select(Item).where(Item.id == callback_data.iid))
    item = item_res.scalar_one_or_none()
    if item and item.source_id:
        src_res = await session.execute(select(Source).where(Source.id == item.source_id))
        src = src_res.scalar_one_or_none()
        if src:
            try:
                target_ids = json.loads(src.target_channel_ids or "[]")
            except Exception:
                target_ids = []
            if target_ids:
                all_channels = await _get_user_channels(db_user, session)
                routed = [c for c in all_channels if c.id in target_ids]
                if routed:
                    await callback.answer()
                    links = await _publish_to_channels(bot, item, routed, no_media=False, session=session)
                    item.status = "published"
                    item.reviewed_by = db_user.chat_id
                    await session.commit()
                    log_ch = await get_setting(session, "log_channel_id")
                    ch_names = ", ".join(c.tag for c in routed)
                    await log_event(
                        session, db_user.chat_id, db_user.username,
                        f"Auto-routed → {ch_names}", item.url or "", bot, log_ch or None,
                    )
                    result_text = "\n".join(links) if links else t("routing_auto", lang, channels=ch_names)
                    try:
                        await callback.message.edit_text(
                            result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML"
                        )
                    except Exception:
                        await callback.message.answer(result_text, parse_mode="HTML")
                    await asyncio.sleep(1.5)
                    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)
                    return

    # ── Check topic-based routing rules ───────────────────────────────────────
    if item:
        from src.db import RoutingRule
        from src.classifier import decode_topic_ids
        item_topic_ids = decode_topic_ids(item.topic_ids or "")
        if item_topic_ids:
            rules_res = await session.execute(
                select(RoutingRule).where(RoutingRule.active == True)
            )
            rules = rules_res.scalars().all()
            matched_cat_ids = {
                r.target_channel_category_id
                for r in rules
                if r.source_topic_id in item_topic_ids
            }
            if matched_cat_ids:
                all_channels = await _get_user_channels(db_user, session)
                routed = [c for c in all_channels if getattr(c, "category_id", None) in matched_cat_ids]
                if routed:
                    await callback.answer()
                    links = await _publish_to_channels(bot, item, routed, no_media=False, session=session)
                    item.status = "published"
                    item.reviewed_by = db_user.chat_id
                    await session.commit()
                    log_ch = await get_setting(session, "log_channel_id")
                    ch_names = ", ".join(c.tag for c in routed)
                    await log_event(
                        session, db_user.chat_id, db_user.username,
                        f"Topic-routed → {ch_names}", item.url or "", bot, log_ch or None,
                    )
                    result_text = "\n".join(links) if links else t("routing_auto", lang, channels=ch_names)
                    try:
                        await callback.message.edit_text(
                            result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML"
                        )
                    except Exception:
                        await callback.message.answer(result_text, parse_mode="HTML")
                    await asyncio.sleep(1.5)
                    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)
                    return

    # ── Normal flow: show channel picker ──────────────────────────────────────
    await state.update_data(pending_item_id=callback_data.iid, no_media=0)
    channels = await _get_user_channels(db_user, session)
    if not channels:
        await callback.answer(t("no_channels_configured", lang), show_alert=True)
        return
    kb = build_channel_picker(channels, lang, no_media=False)
    try:
        await callback.message.edit_text(t("select_channel", lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_channel", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(ReviewActionCD.filter(F.action == "nm"))
async def cb_publish_no_media(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(pending_item_id=callback_data.iid, no_media=1)
    lang = db_user.lang
    channels = await _get_user_channels(db_user, session)
    if not channels:
        await callback.answer(t("no_channels_configured", lang), show_alert=True)
        return
    kb = build_channel_picker(channels, lang, no_media=True)
    try:
        await callback.message.edit_text(t("select_channel", lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_channel", lang), reply_markup=kb)
    await callback.answer()


@router.callback_query(ReviewActionCD.filter(F.action == "ap_cat"))
async def cb_approve_category(
    callback: CallbackQuery,
    callback_data: ReviewActionCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(pending_item_id=callback_data.iid, no_media=0)
    lang = db_user.lang
    result = await session.execute(select(Topic))
    topics = result.scalars().all()
    if not topics:
        await callback.answer(t("no_categories", lang), show_alert=True)
        return
    kb = build_category_picker(topics, lang)
    try:
        await callback.message.edit_text(t("select_category", lang), reply_markup=kb)
    except Exception:
        await callback.message.answer(t("select_category", lang), reply_markup=kb)
    await callback.answer()


# ── Channel pick & publish ─────────────────────────────────────────────────────

@router.callback_query(ChannelPickCD.filter())
async def cb_channel_pick(
    callback: CallbackQuery,
    callback_data: ChannelPickCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user:
        await callback.answer()
        return
    await callback.answer()
    data = await state.get_data()
    item_id = data.get("pending_item_id")
    no_media = bool(callback_data.no_media)

    result = await session.execute(select(Item).where(Item.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        return

    lang = db_user.lang
    channels = await _get_user_channels(db_user, session)

    if callback_data.cid == 0:
        target_channels = channels
    else:
        target_channels = [c for c in channels if c.id == callback_data.cid]

    links = await _publish_to_channels(bot, item, target_channels, no_media, session=session)
    item.status = "published"
    item.reviewed_by = db_user.chat_id
    await session.commit()

    log_ch = await get_setting(session, "log_channel_id")
    ch_names = ", ".join(c.tag for c in target_channels)
    await log_event(session, db_user.chat_id, db_user.username, f"Published → {ch_names}", item.url or "", bot, log_ch or None)

    result_text = "\n".join(links) if links else "Published"
    try:
        await callback.message.edit_text(result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML")
    except Exception:
        await callback.message.answer(result_text, parse_mode="HTML")

    await asyncio.sleep(1.5)
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


@router.callback_query(CategoryPickCD.filter())
async def cb_category_pick(
    callback: CallbackQuery,
    callback_data: CategoryPickCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
    bot: Bot,
):
    if not db_user:
        await callback.answer()
        return
    await callback.answer()
    data = await state.get_data()
    item_id = data.get("pending_item_id")

    result = await session.execute(select(Item).where(Item.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        return

    all_channels = await _get_user_channels(db_user, session)
    target_channels = [c for c in all_channels if c.category_id == callback_data.cat_id]

    if not target_channels:
        await callback.message.answer("No channels in this category.")
        return

    links = await _publish_to_channels(bot, item, target_channels, no_media=False, session=session)
    item.status = "published"
    item.reviewed_by = db_user.chat_id
    await session.commit()

    log_ch = await get_setting(session, "log_channel_id")
    ch_names = ", ".join(c.tag for c in target_channels)
    await log_event(session, db_user.chat_id, db_user.username, f"Published (category) → {ch_names}", item.url or "", bot, log_ch or None)

    lang = db_user.lang
    result_text = "\n".join(links) if links else "Published to category"
    try:
        await callback.message.edit_text(result_text + f"\n\n{t('loading_next', lang)}", parse_mode="HTML")
    except Exception:
        await callback.message.answer(result_text, parse_mode="HTML")

    await asyncio.sleep(1.5)
    await _advance_to_next(bot, callback.from_user.id, db_user, session, state, callback.message)


# ── Publish helpers ────────────────────────────────────────────────────────────

async def _get_user_channels(user: User, session: AsyncSession) -> list:
    """Return channels the user is allowed to post to.

    Logic:
    - Admin users → all active channels (unchanged).
    - Non-admin users with any configured permission → all active channels,
      UNLESS their channel_ids list is explicitly non-empty, in which case
      only those specific channels are returned (opt-in per-user restriction).
    - This fixes the common case where channel_ids defaults to "[]" and
      non-admin users could never post anywhere.
    """
    result = await session.execute(select(Channel).where(Channel.active == True))
    all_channels = result.scalars().all()
    if user.is_admin:
        return list(all_channels)
    allowed_ids = user.allowed_channel_ids
    if allowed_ids:
        return [c for c in all_channels if c.id in allowed_ids]
    # Non-admin with empty channel_ids list → grant access to all channels
    # (channel_ids restriction is opt-in; empty means "no restriction set")
    return list(all_channels)


async def _publish_to_channels(
    bot: Bot, item: Item, channels: list, no_media: bool,
    session: AsyncSession | None = None,
) -> list[str]:
    """Publish item to one or more channels. Returns list of post links."""
    links = []
    for channel in channels:
        try:
            link = await _send_to_channel(bot, item, channel, no_media, session=session)
            if link:
                links.append(link)
        except Exception as e:
            logger.error("Publish to %s failed: %s", channel.tag, e)
    return links


async def _send_to_channel(
    bot: Bot, item: Item, channel: Channel, no_media: bool,
    session: AsyncSession | None = None,
) -> Optional[str]:
    """Send a single item to a Telegram channel. Returns post link.

    If the channel has an enabled watermark and the item has a photo, we
    download the photo, overlay the watermark via Pillow, and send the
    result as in-memory bytes. Any failure in the watermark step falls
    back to sending the original media URL.
    If the channel has a custom_prompt, the item text is rewritten by it
    before formatting (without mutating the DB record).
    """
    # Apply channel-specific prompt if configured (non-destructive copy)
    publish_item = item
    ch_prompt = getattr(channel, "custom_prompt", "") or ""
    if ch_prompt.strip() and session:
        try:
            from src.ai import apply_prompt
            rewritten = await apply_prompt(item.title or "", item.text or "", ch_prompt.strip(), session)
            if rewritten:
                import copy
                publish_item = copy.copy(item)
                publish_item.text = rewritten
        except Exception as _cpe:
            logger.debug("channel custom_prompt apply failed: %s", _cpe)
    text = format_post_text(publish_item, channel)
    chat_id = channel.tag

    sent = None
    if item.media_url and not no_media:
        sent = await _send_photo_with_optional_watermark(bot, chat_id, item.media_url, text, channel)
        if sent is None:
            try:
                sent = await bot.send_message(chat_id, text, parse_mode="HTML")
            except Exception:
                sent = None
    else:
        try:
            sent = await bot.send_message(chat_id, text, parse_mode="HTML")
        except Exception as exc:
            logger.warning("send_message to %s failed: %s", chat_id, exc)

    if sent:
        tag = channel.tag.lstrip("@")
        return f"<a href='https://t.me/{tag}/{sent.message_id}'>{channel.name}</a>"
    return None


async def _send_photo_with_optional_watermark(
    bot: Bot,
    chat_id: str,
    media_url: str,
    caption: str,
    channel: Channel,
):
    """Send a photo, applying the channel's watermark if configured."""
    use_wm = bool(getattr(channel, "watermark_enabled", False) and channel.watermark_data)

    if use_wm:
        try:
            from src.watermark import apply_watermark, fetch_image_bytes
            base = await fetch_image_bytes(media_url)
            if base:
                stamped = apply_watermark(
                    base, channel.watermark_data,
                    position=channel.watermark_pos or "BR",
                )
                if stamped:
                    return await bot.send_photo(
                        chat_id,
                        photo=BufferedInputFile(stamped, filename="post.jpg"),
                        caption=caption,
                        parse_mode="HTML",
                    )
        except Exception as exc:
            logger.warning("watermark overlay failed for %s: %s", channel.tag, exc)

    # Fallback: send original media URL, Telegram fetches it.
    try:
        return await bot.send_photo(chat_id, photo=media_url, caption=caption, parse_mode="HTML")
    except Exception as exc:
        logger.warning("send_photo to %s failed: %s", chat_id, exc)
        return None


async def show_channel_picker_for_item(
    message: Message,
    user: User,
    session: AsyncSession,
    item_id: int,
    no_media: bool,
):
    lang = user.lang
    channels = await _get_user_channels(user, session)
    if not channels:
        await message.answer(t("no_channels_configured", lang))
        return
    kb = build_channel_picker(channels, lang, no_media=no_media)
    await message.answer(t("select_channel", lang), reply_markup=kb)
