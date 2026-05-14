"""Shared AI helpers used by both the scheduler and the review handler."""
from __future__ import annotations

import logging
import os
import re

from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_setting

logger = logging.getLogger(__name__)

_PERSIAN_PROMPT = (
    "این متن خبری را به فارسی روان ترجمه کن. "
    "فقط متن ترجمه‌شده را مستقیم برگردان. "
    "هیچ برچسبی مثل 'ترجمه:' یا 'Translation:' اضافه نکن."
)

_LABEL_RE = re.compile(
    r'^\s*(ترجمه|translation|بازنویسی|rewrite|خروجی|output|متن ترجمه شده|متن ترجمه‌شده)\s*:\s*',
    re.IGNORECASE | re.MULTILINE,
)


def _clean_ai_output(text: str) -> str:
    """Strip label prefixes (e.g. 'ترجمه:') that the AI sometimes echoes back."""
    text = text.strip()
    text = _LABEL_RE.sub('', text)
    # Also strip bold markdown label variants: **ترجمه:**
    text = re.sub(r'^\*{1,2}[^*]+\*{1,2}\s*:\s*', '', text, flags=re.IGNORECASE)
    return text.strip()


def _is_persian(text: str) -> bool:
    """Return True if text already contains >15% Persian/Arabic Unicode chars."""
    if not text:
        return False
    persian_chars = sum(1 for c in text if "\u0600" <= c <= "\u06ff")
    return (persian_chars / len(text)) > 0.15


async def process_item_text(
    title: str,
    text: str,
    src_prompt: str | None,
    session: AsyncSession,
) -> tuple[str, str, bool]:
    """Two-step pipeline: source-prompt rewrite → Persian translation.

    Step 1 — if *src_prompt* is set, apply it (rewrite / format the English text).
    Step 2 — if ``auto_translate_fa`` == ``"1"`` and the text is not already
              Persian, translate body AND title to Persian.

    Returns ``(new_title, new_text, changed)``.
    """
    current_title = title
    current_text = text
    changed = False

    if src_prompt and src_prompt.strip():
        result = await apply_prompt(title, current_text, src_prompt.strip(), session)
        if result:
            current_text = result
            changed = True

    auto_fa = (await get_setting(session, "auto_translate_fa", "")).strip()
    if auto_fa == "1":
        if not _is_persian(current_text):
            result = await apply_prompt("", current_text, _PERSIAN_PROMPT, session)
            if result:
                current_text = result
                changed = True
        if current_title and not _is_persian(current_title):
            result = await apply_prompt("", current_title, _PERSIAN_PROMPT, session)
            if result:
                current_title = result
                changed = True

    return current_title, current_text, changed


async def apply_prompt(
    title: str,
    text: str,
    prompt: str,
    session: AsyncSession,
) -> str | None:
    """Run `prompt` against `title + text` via Groq.

    Returns the processed text on success, or None on failure (caller keeps
    the original content).  The prompt is injected as the system message so
    the admin controls everything about the transformation (translate, summarise,
    reformat, etc.).
    """
    if not prompt or not prompt.strip():
        return None

    groq_key = await get_setting(session, "groq_api_key") or os.getenv("GROQ_API_KEY", "")
    if not groq_key:
        logger.debug("apply_prompt: no Groq key configured, skipping")
        return None

    user_content = f"{title}\n\n{text}".strip()
    if not user_content:
        return None

    # Truncate to keep within token limits
    user_content = user_content[:3000]

    # Build system message: master_prompt (global memory) + task prompt
    master = (await get_setting(session, "master_prompt", "")).strip()
    full_system = f"{master}\n\n---\n\n{prompt.strip()}" if master else prompt.strip()
    model = (await get_setting(session, "translation_model", "")).strip() or "llama-3.1-8b-instant"

    # Path A — direct Groq SDK
    try:
        import groq as groq_sdk
        client = groq_sdk.AsyncGroq(api_key=groq_key)
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": full_system},
                {"role": "user", "content": user_content},
            ],
            max_tokens=1024,
            temperature=0.3,
        )
        result = _clean_ai_output(resp.choices[0].message.content or "")
        if result:
            return result
    except Exception as exc:
        err = str(exc).lower()
        blocked = "403" in err or "access denied" in err or "forbidden" in err
        if not blocked:
            logger.warning("apply_prompt Groq error (non-block): %s", exc)
            return None
        # blocked → fall through to proxy

    # Path B — Railway proxy fallback
    try:
        import httpx
        proxy_url = os.getenv(
            "REWRITE_PROXY_URL",
            "https://iran-news-dashboard-production.up.railway.app/api/rewrite",
        )
        async with httpx.AsyncClient(timeout=45) as c:
            r = await c.post(
                proxy_url,
                json={
                    "title": title[:500],
                    "description": text[:2500],
                    "userPrompt": full_system,
                    "model": model,
                },
            )
            if r.status_code != 200:
                return None
            data = r.json()
            result = _clean_ai_output(data.get("description") or data.get("title") or "")
            return result or None
    except Exception as exc:
        logger.warning("apply_prompt proxy error: %s", exc)
        return None
