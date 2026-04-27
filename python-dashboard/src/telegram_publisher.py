"""Telegram Bot API publisher.

Uses the official Bot API (https://core.telegram.org/bots/api) which is the
simplest, most reliable way to post to a channel:

  1. User creates a bot via @BotFather → gets bot_token
  2. User adds the bot as ADMIN to their channel
  3. We POST to https://api.telegram.org/bot<token>/sendMessage or sendPhoto

No phone/OTP/session storage required — perfect for a stateless web app.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

import httpx

log = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
# Caption max length per Telegram API
CAPTION_LIMIT = 1024
# Plain text message max length
MESSAGE_LIMIT = 4096


def _escape_html(s: str) -> str:
    """Escape text for Telegram's HTML parse mode."""
    if not s:
        return ""
    return (
        s.replace("&", "&amp;")
         .replace("<", "&lt;")
         .replace(">", "&gt;")
    )


def _truncate(s: str, limit: int) -> str:
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def format_article_message(article: dict, *, include_image_url: bool = False) -> str:
    """Format a news article as Telegram-flavored HTML."""
    title = _escape_html((article.get("title") or "").strip())
    desc = _escape_html((article.get("description") or "").strip())
    source = _escape_html((article.get("source") or "").strip())
    url = (article.get("url") or "").strip()
    api_source = (article.get("apiSource") or "").upper()

    parts: list[str] = []
    if title:
        parts.append(f"📰 <b>{title}</b>")
    if desc:
        parts.append(desc)

    footer_bits: list[str] = []
    if source:
        footer_bits.append(f"📡 <i>{source}</i>")
    if api_source:
        footer_bits.append(f"via {api_source}")
    if footer_bits:
        parts.append(" · ".join(footer_bits))

    if url:
        parts.append(f'🔗 <a href="{_escape_html(url)}">Read full article</a>')

    return "\n\n".join(parts)


def format_tweet_message(tweet: dict) -> str:
    """Format a tweet as Telegram-flavored HTML."""
    text = _escape_html((tweet.get("text") or "").strip())
    author = tweet.get("author") or {}
    name = _escape_html((author.get("name") or "").strip())
    username = _escape_html((author.get("username") or "").strip())
    url = (tweet.get("url") or "").strip()

    parts: list[str] = []
    header = "🐦"
    if name:
        header += f" <b>{name}</b>"
    if username:
        header += f" <i>@{username}</i>"
    parts.append(header)
    if text:
        parts.append(text)
    if url:
        parts.append(f'🔗 <a href="{_escape_html(url)}">View on X</a>')

    return "\n\n".join(parts)


class TelegramError(Exception):
    """Raised when Telegram API returns an error or HTTP fails."""


async def _post(client: httpx.AsyncClient, token: str, method: str, payload: dict) -> dict:
    """Call a Bot API method and return the parsed `result`. Raises TelegramError on failure."""
    url = f"{TELEGRAM_API}/bot{token}/{method}"
    try:
        r = await client.post(url, json=payload, timeout=20)
    except httpx.HTTPError as e:
        raise TelegramError(f"network: {e}") from e

    try:
        data = r.json()
    except Exception:
        raise TelegramError(f"non-json response (HTTP {r.status_code})")

    if not data.get("ok"):
        desc = data.get("description") or f"HTTP {r.status_code}"
        raise TelegramError(desc)
    return data.get("result") or {}


async def get_me(token: str) -> dict:
    """Verify a bot token by calling /getMe. Raises TelegramError on failure."""
    if not token or not token.strip():
        raise TelegramError("bot token is empty")
    async with httpx.AsyncClient() as client:
        return await _post(client, token.strip(), "getMe", {})


async def get_chat(token: str, chat_id: str) -> dict:
    """Verify the bot can access a chat/channel by calling /getChat.
    Returns chat metadata: id, title, type, username, member_count (where available)."""
    if not chat_id or not chat_id.strip():
        raise TelegramError("chat id is empty")
    cid = _normalize_chat_id(chat_id)
    async with httpx.AsyncClient() as client:
        chat = await _post(client, token.strip(), "getChat", {"chat_id": cid})
        # Try to enrich with member count (channels only)
        try:
            count = await _post(client, token.strip(), "getChatMemberCount", {"chat_id": cid})
            if isinstance(count, int):
                chat["member_count"] = count
        except TelegramError:
            pass
        return chat


async def send_test_message(token: str, chat_id: str) -> dict:
    """Send a friendly test message to confirm full setup works."""
    text = (
        "✅ <b>Iran News Dashboard — Connection Test</b>\n\n"
        "Your bot is connected and can post here. "
        "News articles and tweets you publish from the dashboard will appear in this channel.\n\n"
        "<i>You can safely delete this message.</i>"
    )
    return await send_text(token, _normalize_chat_id(chat_id), text, disable_preview=True)


async def send_text(token: str, chat_id: str, text: str, *, disable_preview: bool = False) -> dict:
    """Send a plain HTML-formatted text message."""
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": _truncate(text, MESSAGE_LIMIT),
        "parse_mode": "HTML",
        "disable_web_page_preview": disable_preview,
    }
    async with httpx.AsyncClient() as client:
        return await _post(client, token.strip(), "sendMessage", payload)


async def send_photo(token: str, chat_id: str, photo_url: str, caption: str) -> dict:
    """Send a photo with HTML-formatted caption."""
    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "photo": photo_url,
        "caption": _truncate(caption, CAPTION_LIMIT),
        "parse_mode": "HTML",
    }
    async with httpx.AsyncClient() as client:
        return await _post(client, token.strip(), "sendPhoto", payload)


def _normalize_chat_id(chat_id: str) -> str:
    """Normalize the various ways users paste a chat/channel reference.

    Handles:
      - "@channelname"           -> "@channelname"
      - "channelname"            -> "@channelname"
      - "-1001234567890"         -> "-1001234567890"
      - "1234567890"             -> "1234567890"
      - "https://t.me/channel"   -> "@channel"
      - "http://t.me/channel/42" -> "@channel"
      - "t.me/channel"           -> "@channel"
      - "telegram.me/channel"    -> "@channel"
    Private invite links (t.me/+xxx or t.me/joinchat/xxx) cannot be used to post,
    so we strip the prefix and return the raw fragment unchanged so the caller
    sees a "chat not found" error from Telegram (which we humanize in the UI).
    """
    s = (chat_id or "").strip()
    if not s:
        return s

    # Strip URL prefixes
    came_from_url = False
    url_match = re.match(
        r"^(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog)/(.+)$",
        s,
        re.IGNORECASE,
    )
    if url_match:
        s = url_match.group(1).strip()
        # Remove trailing message id like "/123" or "/s/123"
        s = s.split("/")[0].lstrip("@")
        came_from_url = True

    # Numeric (positive or negative) — use as-is
    if re.fullmatch(r"-?\d+", s):
        return s
    # Already prefixed with @
    if s.startswith("@"):
        return s
    # Private invite link fragment ("+abc..." or "joinchat") — pass through unchanged
    # (Telegram will return a clear error since bots can't post to invite-only chats)
    if s.startswith("+") or s.lower() == "joinchat":
        return s
    # Looks like a public channel username — prefix with @
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,}", s):
        return "@" + s
    # If user pasted a URL, anything left at this point should still be treated as username
    if came_from_url and re.fullmatch(r"[A-Za-z0-9_]+", s):
        return "@" + s
    return s


async def publish_article(token: str, chat_id: str, article: dict) -> dict:
    """Publish a single article. Uses sendPhoto if image present, else sendMessage."""
    chat_id = _normalize_chat_id(chat_id)
    image_url = (article.get("imageUrl") or "").strip()
    caption = format_article_message(article)

    if image_url:
        try:
            return await send_photo(token, chat_id, image_url, caption)
        except TelegramError as e:
            # Telegram occasionally rejects images (size, format) — fall back to text
            log.warning("sendPhoto failed (%s) — falling back to text", e)
    return await send_text(token, chat_id, caption)


async def publish_tweet(token: str, chat_id: str, tweet: dict) -> dict:
    """Publish a single tweet. Uses sendPhoto if media present, else sendMessage."""
    chat_id = _normalize_chat_id(chat_id)
    media_url = (tweet.get("mediaUrl") or "").strip()
    caption = format_tweet_message(tweet)

    if media_url:
        try:
            return await send_photo(token, chat_id, media_url, caption)
        except TelegramError as e:
            log.warning("tweet sendPhoto failed (%s) — falling back to text", e)
    return await send_text(token, chat_id, caption)


async def publish_batch(
    token: str,
    chat_id: str,
    items: list[dict],
    *,
    kind: str = "article",
    delay_seconds: float = 1.2,
) -> dict:
    """Publish multiple items sequentially with a delay (Telegram bots: ~1 msg/sec per chat).

    Returns: {sent, failed, errors: [{index, error}]}
    """
    sent = 0
    failed = 0
    errors: list[dict] = []
    for i, item in enumerate(items):
        if i > 0:
            await asyncio.sleep(delay_seconds)
        try:
            if kind == "tweet":
                await publish_tweet(token, chat_id, item)
            else:
                await publish_article(token, chat_id, item)
            sent += 1
        except TelegramError as e:
            failed += 1
            errors.append({"index": i, "error": str(e)})
            log.warning("publish_batch[%d] failed: %s", i, e)
    return {"sent": sent, "failed": failed, "errors": errors}
