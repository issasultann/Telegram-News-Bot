"""Watermark overlay utilities (Pillow).

Used by the publish path to stamp a channel-specific PNG onto outgoing photos.
Watermark images are stored as base64 strings in `Channel.watermark_data` so
the bot has no filesystem dependency on Railway (which would lose files on
redeploy without a persistent volume).
"""
from __future__ import annotations

import base64
import io
import logging
from typing import Optional

import httpx
from PIL import Image

logger = logging.getLogger(__name__)

POSITIONS = {"TL", "TR", "BL", "BR", "C"}
DEFAULT_POSITION = "BR"
WATERMARK_SCALE = 0.20  # watermark is 20% of base image's shorter side
PADDING_RATIO = 0.02    # 2% padding from edges


def _decode_b64(b64: str) -> Optional[Image.Image]:
    try:
        raw = base64.b64decode(b64)
        img = Image.open(io.BytesIO(raw))
        return img.convert("RGBA")
    except Exception as e:
        logger.warning("Failed to decode watermark b64: %s", e)
        return None


def _placement(base_w: int, base_h: int, wm_w: int, wm_h: int, pos: str) -> tuple[int, int]:
    pad_x = int(base_w * PADDING_RATIO)
    pad_y = int(base_h * PADDING_RATIO)
    if pos == "TL":
        return pad_x, pad_y
    if pos == "TR":
        return base_w - wm_w - pad_x, pad_y
    if pos == "BL":
        return pad_x, base_h - wm_h - pad_y
    if pos == "C":
        return (base_w - wm_w) // 2, (base_h - wm_h) // 2
    # default: BR
    return base_w - wm_w - pad_x, base_h - wm_h - pad_y


def apply_watermark(image_bytes: bytes, watermark_b64: str, position: str = DEFAULT_POSITION) -> Optional[bytes]:
    """Overlay watermark onto image bytes. Returns new image bytes (JPEG/PNG).

    Returns None on any failure so the caller can fall back to the original.
    """
    if not image_bytes or not watermark_b64:
        return None
    try:
        base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    except Exception as e:
        logger.warning("Failed to open base image: %s", e)
        return None

    wm = _decode_b64(watermark_b64)
    if wm is None:
        return None

    # Scale watermark to ~20% of the shorter side of the base image.
    short = min(base.width, base.height)
    target = max(40, int(short * WATERMARK_SCALE))
    ratio = target / max(wm.width, wm.height)
    new_size = (max(1, int(wm.width * ratio)), max(1, int(wm.height * ratio)))
    wm_resized = wm.resize(new_size, Image.LANCZOS)

    pos = position if position in POSITIONS else DEFAULT_POSITION
    xy = _placement(base.width, base.height, wm_resized.width, wm_resized.height, pos)

    base.alpha_composite(wm_resized, dest=xy)

    out = io.BytesIO()
    # JPEG output is smaller; flatten alpha onto white if no transparency in base.
    rgb = base.convert("RGB")
    rgb.save(out, format="JPEG", quality=88, optimize=True)
    return out.getvalue()


async def fetch_image_bytes(url: str, timeout: float = 10.0) -> Optional[bytes]:
    """Download image from URL. Returns bytes or None."""
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as c:
            r = await c.get(url)
            if r.status_code == 200:
                return r.content
    except Exception as e:
        logger.info("fetch_image_bytes failed for %s: %s", url, e)
    return None


async def fetch_screenshot_bytes(url: str, timeout: float = 30.0) -> Optional[bytes]:
    """Lightweight 'screenshot' via WordPress mShots — no API key, no Playwright.

    mShots is a free public service that renders any URL. The first request
    triggers server-side rendering and serves a "Generating Preview…"
    placeholder via a 307 redirect to ``s0.wp.com/mshots/v1/default``.
    Subsequent requests return the cached, real screenshot.

    We poll up to 5 times with exponential backoff (4 → 6 → 8 → 10 → 12s)
    and bail out as soon as the response is no longer the placeholder.
    """
    if not url:
        return None
    base = "https://s.wordpress.com/mshots/v1/"
    target = httpx.URL(base + url, params={"w": "1024", "h": "768"})

    import asyncio
    delays = [4.0, 6.0, 8.0, 10.0, 12.0]
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as c:
            for attempt, wait in enumerate([0.0] + delays):
                if wait:
                    await asyncio.sleep(wait)
                try:
                    r = await c.get(target)
                except Exception as e:
                    logger.info("mShots attempt %d HTTP error: %s", attempt, e)
                    continue
                if r.status_code != 200:
                    continue

                # Final URL after redirects: the placeholder lives at
                # s0.wp.com/mshots/v1/default. Anything else is the real shot.
                final_url = str(r.url).lower()
                is_placeholder = "/mshots/v1/default" in final_url
                # Real screenshots are usually >50 KB; the placeholder PNG is ~30 KB.
                size_ok = len(r.content) > 50_000

                if not is_placeholder and size_ok:
                    logger.info("mShots ready after %d attempts (%d bytes)", attempt + 1, len(r.content))
                    return r.content

                logger.debug(
                    "mShots not ready (attempt %d, placeholder=%s, %d bytes)",
                    attempt + 1, is_placeholder, len(r.content),
                )
    except Exception as e:
        logger.info("fetch_screenshot_bytes outer error: %s", e)
    return None
