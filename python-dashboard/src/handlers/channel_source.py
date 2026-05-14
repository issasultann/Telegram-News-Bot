"""Handler for channel_post updates — stores posts from configured Telegram channel sources."""
from __future__ import annotations

import logging
from datetime import datetime

from aiogram import Router
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.classifier import classify_item, encode_topic_ids
from src.db import Item, Source, get_setting, is_duplicate, mark_seen
from src.ai import apply_prompt

logger = logging.getLogger(__name__)
router = Router()


@router.channel_post()
async def handle_channel_post(message: Message, session: AsyncSession):
    """Store a channel post as a pending review item when the channel is a configured source.

    Requirements:
    - The bot must be an admin (or member) of the Telegram channel.
    - A Source of type='channel' must exist with url_or_handle matching the channel's
      @username or numeric chat_id.
    """
    chat = message.chat
    chat_id_str = str(chat.id)
    chat_id_abs = str(abs(chat.id))  # some sources stored without leading -100
    username = (chat.username or "").lower().lstrip("@")

    result = await session.execute(
        select(Source).where(Source.type == "channel", Source.active == True)
    )
    channel_sources = result.scalars().all()

    matched_source: Source | None = None
    for src in channel_sources:
        # Normalise stored handle: strip @, lowercase
        handle = src.url_or_handle.strip().lstrip("@").lower()
        handle_abs = handle.lstrip("-")
        if (
            handle == chat_id_str
            or handle_abs == chat_id_abs
            or handle_abs == chat_id_str.lstrip("-")
            or (username and handle == username)
        ):
            matched_source = src
            break

    if not matched_source:
        logger.debug(
            "channel_post from chat %s (@%s) — no matching source found (active channel sources: %d)",
            chat_id_str, username, len(channel_sources),
        )
        return

    text = message.text or message.caption or ""
    if not text.strip():
        return

    url = (
        f"https://t.me/{chat.username}/{message.message_id}"
        if chat.username
        else f"tg://channel?id={chat.id}&msg_id={message.message_id}"
    )
    title = text[:200]

    if await is_duplicate(session, url, title):
        return

    topic_ids: list = []
    try:
        topic_ids = await classify_item("", text, session, use_ai_fallback=False)
    except Exception:
        pass

    # Apply source custom_prompt; fallback to global auto-translate to Persian
    stored_text = text
    ai_processed = False
    src_prompt = (matched_source.custom_prompt or "").strip()
    if not src_prompt:
        _auto_fa = await get_setting(session, "auto_translate_fa", "")
        if _auto_fa == "1":
            src_prompt = (
                "این متن خبری را به فارسی روان ترجمه کن. "
                "فقط متن ترجمه‌شده را برگردان، هیچ توضیح اضافه‌ای ندهی."
            )
    if src_prompt:
        try:
            processed = await apply_prompt("", text, src_prompt, session)
            if processed:
                stored_text = processed
                ai_processed = True
                logger.info(
                    "channel_post: prompt applied for @%s — original %d chars → processed %d chars",
                    chat.username or chat.id, len(text), len(processed),
                )
        except Exception as perr:
            logger.debug("channel_post prompt apply failed: %s", perr)

    item = Item(
        source_type="channel",
        source_id=matched_source.id,
        source_label=f"@{chat.username}" if chat.username else chat_id_str,
        title="",
        text=stored_text,
        ai_processed=ai_processed,
        url=url,
        media_url=None,
        published_at=message.date.isoformat() if message.date else "",
        topic_ids=encode_topic_ids(topic_ids),
        status="pending",
        fetched_at=datetime.utcnow(),
    )
    session.add(item)
    await mark_seen(session, url, title)
    await session.commit()
    logger.info(
        "Stored channel post from @%s (source_id=%d) as pending item",
        chat.username or chat.id,
        matched_source.id,
    )
