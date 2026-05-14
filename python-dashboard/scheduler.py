"""APScheduler — periodically fetches news/tweets and writes to the DB."""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import AsyncSessionLocal, Item, Source, get_setting, is_duplicate, mark_seen
from src.classifier import classify_item, encode_topic_ids
from src.ai import apply_prompt
from sqlalchemy import select

logger = logging.getLogger(__name__)

_scheduler: Optional[AsyncIOScheduler] = None


async def _fetch_and_store() -> None:
    """Main periodic task — fetch all configured sources and write new items to DB."""
    async with AsyncSessionLocal() as session:
        try:
            await _run_fetch(session)
        except Exception as exc:
            logger.error("Scheduler fetch error: %s", exc, exc_info=True)


async def _run_fetch(session: AsyncSession) -> None:
    """Fetch from website/rss sources + twitter sources and save pending items."""

    result = await session.execute(select(Source).where(Source.active == True))
    sources = result.scalars().all()

    twitter_sources = [s for s in sources if s.type == "twitter"]
    website_sources = [s for s in sources if s.type == "website"]

    twitter_handles = []
    twitter_hashtags = []
    for src in twitter_sources:
        handle = src.url_or_handle.strip()
        if handle.startswith("#"):
            twitter_hashtags.append(handle[1:])
        elif handle.startswith("@"):
            twitter_handles.append(handle[1:])
        else:
            twitter_hashtags.append(handle)

    new_count = 0
    ai_budget = 10  # max AI classify calls per cycle (cost/rate-limit control)

    # Build source_id→custom_prompt lookup
    source_prompt_map: dict[int, str] = {
        s.id: s.custom_prompt for s in sources if s.custom_prompt and s.custom_prompt.strip()
    }
    prompt_budget = 9999  # apply source prompt to ALL fetched items (no budget limit)

    # Global auto-translate to Persian (used when source has no custom_prompt)
    _auto_fa = await get_setting(session, "auto_translate_fa", "")
    global_auto_prompt = (
        "این متن خبری را به فارسی روان ترجمه کن. "
        "فقط متن ترجمه‌شده را برگردان، هیچ توضیح اضافه‌ای ندهی."
    ) if _auto_fa == "1" else None

    # Build a domain→source_id lookup for website sources (best-effort)
    website_domain_map: dict[str, int] = {}
    for s in website_sources:
        try:
            from urllib.parse import urlparse
            d = urlparse(s.url_or_handle).netloc or s.url_or_handle.lower()
            website_domain_map[d.lower()] = s.id
        except Exception:
            pass
    fallback_website_id: int | None = website_sources[0].id if website_sources else None

    # Build handle→source_id for twitter sources
    twitter_handle_map: dict[str, int] = {}
    for s in twitter_sources:
        h = s.url_or_handle.strip().lstrip("@#").lower()
        twitter_handle_map[h] = s.id

    if website_sources:
        try:
            keywords = ",".join(
                s.filters for s in website_sources if s.filters
            )
            topic_query = "Iran"
            from src.news import fetch_all_news
            data = await fetch_all_news(topic=topic_query, keywords=keywords)
            articles = data.get("articles", [])
            for art in articles:
                url = art.get("url", "")
                title = art.get("title", "")
                if await is_duplicate(session, url, title):
                    continue
                description = art.get("description", "")
                use_ai = ai_budget > 0
                try:
                    topic_ids = await classify_item(title, description, session, use_ai_fallback=use_ai)
                    if use_ai:
                        ai_budget -= 1
                except Exception as cerr:
                    logger.debug("classify failed: %s", cerr)
                    topic_ids = []
                # Resolve source_id: match by domain or fall back to first website source
                src_domain = ""
                try:
                    from urllib.parse import urlparse
                    src_domain = urlparse(url).netloc.lower()
                except Exception:
                    pass
                resolved_src_id = website_domain_map.get(src_domain) or fallback_website_id
                item_title = title
                item_text = description
                # Apply source custom_prompt; fallback to global auto-translate
                item_ai_processed = False
                _src_prompt = (source_prompt_map.get(resolved_src_id) if resolved_src_id else None)
                _prompt_to_use = _src_prompt or global_auto_prompt
                if _prompt_to_use and prompt_budget > 0:
                    try:
                        processed = await apply_prompt(item_title, item_text, _prompt_to_use, session)
                        if processed:
                            item_text = processed
                            item_ai_processed = True
                            prompt_budget -= 1
                    except Exception as perr:
                        logger.debug("custom_prompt/auto-translate apply failed: %s", perr)
                item = Item(
                    source_type="website",
                    source_id=resolved_src_id,
                    source_label=art.get("source", ""),
                    title=item_title,
                    text=item_text,
                    ai_processed=item_ai_processed,
                    url=url,
                    media_url=art.get("imageUrl") or art.get("image_url"),
                    published_at=art.get("publishedAt", ""),
                    topic_ids=encode_topic_ids(topic_ids),
                    status="pending",
                    fetched_at=datetime.utcnow(),
                )
                session.add(item)
                await mark_seen(session, url, title)
                new_count += 1
        except Exception as exc:
            logger.warning("Website fetch error: %s", exc)


    if twitter_hashtags or twitter_handles:
        bearer_token = await get_setting(session, "twitter_bearer_token") or os.getenv("TWITTER_BEARER_TOKEN", "")
        rapidapi_key = await get_setting(session, "rapidapi_twitter_key") or os.getenv("RAPIDAPI_TWITTER_KEY", "")
        twitterapiio_key = await get_setting(session, "twitterapiio_key") or os.getenv("TWITTERAPIIO_KEY", "")
        blacklist_raw = await get_setting(session, "twitter_blacklist", "[]")
        try:
            blacklist = json.loads(blacklist_raw)
        except Exception:
            blacklist = []
        try:
            from src.twitter_scraper import fetch_hashtags
            all_tags = twitter_hashtags + twitter_handles
            tw_data = await fetch_hashtags(
                all_tags,
                bearer_token=bearer_token or None,
                rapidapi_key=rapidapi_key or None,
                twitterapiio_key=twitterapiio_key or None,
            )
            # fetch_hashtags returns {results: [{hashtag, tweets:[...tweet_objs]}, ...]}
            # Must iterate the nested tweets list inside each hashtag group
            for hashtag_group in tw_data.get("results", []):
                hashtag_tag = hashtag_group.get("hashtag", "")
                # Assign src_id for this hashtag group
                group_src_id = twitter_handle_map.get(hashtag_tag.lower())
                if group_src_id is None and twitter_sources:
                    group_src_id = twitter_sources[0].id
                for tw in hashtag_group.get("tweets", []):
                    # author is a nested dict: {name, username, profileImageUrl}
                    author_obj = tw.get("author") or {}
                    author_username = author_obj.get("username", "") if isinstance(author_obj, dict) else str(author_obj)
                    author_name = author_obj.get("name", author_username) if isinstance(author_obj, dict) else author_username
                    if author_username and any(b.lstrip("@") == author_username.lstrip("@") for b in blacklist):
                        continue
                    url = tw.get("url", "")
                    tweet_text = (tw.get("text") or tw.get("snippet") or "").strip()
                    title = tweet_text[:200]
                    if not tweet_text:
                        continue
                    if await is_duplicate(session, url, title):
                        continue
                    use_ai = ai_budget > 0
                    try:
                        topic_ids = await classify_item("", tweet_text, session, use_ai_fallback=use_ai)
                        if use_ai:
                            ai_budget -= 1
                    except Exception as cerr:
                        logger.debug("classify failed: %s", cerr)
                        topic_ids = []
                    # Resolve src_id: prefer per-author match, else hashtag group's src
                    author_key = author_username.lstrip("@").lower()
                    tw_src_id = twitter_handle_map.get(author_key) or group_src_id
                    tweet_ai_processed = False
                    processed_tweet = tweet_text
                    _tw_src_prompt = (source_prompt_map.get(tw_src_id) if tw_src_id else None)
                    _tw_prompt = _tw_src_prompt or global_auto_prompt
                    if _tw_prompt and prompt_budget > 0:
                        try:
                            processed = await apply_prompt("", tweet_text, _tw_prompt, session)
                            if processed:
                                processed_tweet = processed
                                tweet_ai_processed = True
                                prompt_budget -= 1
                        except Exception as perr:
                            logger.debug("auto-translate (twitter) failed: %s", perr)
                    display_label = f"@{author_username}" if author_username else f"#{hashtag_tag}"
                    item = Item(
                        source_type="twitter",
                        source_id=tw_src_id,
                        source_label=display_label,
                        title="",
                        text=processed_tweet,
                        ai_processed=tweet_ai_processed,
                        url=url,
                        media_url=tw.get("imageUrl") or tw.get("image"),
                        published_at=tw.get("createdAt") or tw.get("date", ""),
                        topic_ids=encode_topic_ids(topic_ids),
                        status="pending",
                        fetched_at=datetime.utcnow(),
                    )
                    session.add(item)
                    await mark_seen(session, url, title)
                    new_count += 1
        except Exception as exc:
            logger.warning("Twitter fetch error: %s", exc)

    if new_count:
        await session.commit()
        logger.info("Scheduler: stored %d new items", new_count)
    else:
        logger.debug("Scheduler: no new items")


async def get_interval_minutes(session: AsyncSession) -> int:
    val = await get_setting(session, "scheduler_interval_minutes", "5")
    try:
        return max(1, int(val))
    except Exception:
        return 5


async def _get_interval_from_db() -> int:
    async with AsyncSessionLocal() as session:
        return await get_interval_minutes(session)


def start_scheduler(interval_minutes: int = 5) -> AsyncIOScheduler:
    global _scheduler
    if _scheduler and _scheduler.running:
        return _scheduler

    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(
        _fetch_and_store,
        trigger="interval",
        minutes=interval_minutes,
        id="news_fetch",
        replace_existing=True,
        max_instances=1,
        next_run_time=datetime.utcnow(),
    )
    _scheduler.start()
    logger.info("Scheduler started — fetching every %d minutes", interval_minutes)
    return _scheduler


async def start_scheduler_async() -> AsyncIOScheduler:
    """Read interval from DB then start the scheduler (call from async context)."""
    try:
        interval = await _get_interval_from_db()
    except Exception:
        interval = 5
    return start_scheduler(interval)


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
