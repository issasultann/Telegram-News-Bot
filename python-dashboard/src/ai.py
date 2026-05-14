"""Shared AI helpers used by both the scheduler and the review handler."""
from __future__ import annotations

import logging
import os

from sqlalchemy.ext.asyncio import AsyncSession

from src.db import get_setting

logger = logging.getLogger(__name__)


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

    # Path A — direct Groq SDK
    try:
        import groq as groq_sdk
        model = (await get_setting(session, "translation_model", "")).strip() or "llama-3.1-8b-instant"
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
        result = (resp.choices[0].message.content or "").strip()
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
                    "userPrompt": prompt.strip(),
                    "model": "llama-3.1-8b-instant",
                },
            )
            if r.status_code != 200:
                return None
            data = r.json()
            result = (data.get("description") or data.get("title") or "").strip()
            return result or None
    except Exception as exc:
        logger.warning("apply_prompt proxy error: %s", exc)
        return None
