"""Statistics handler — per-user, per-channel, per-source daily breakdown."""
from __future__ import annotations

import logging
from datetime import datetime, date
from aiogram import Router
from aiogram.types import CallbackQuery
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Channel, EventLog, Item, Source, User
from src.i18n import t
from src.keyboards.main_menu import build_main_menu

logger = logging.getLogger(__name__)
router = Router()


async def show_statistics(callback: CallbackQuery, user: User, session: AsyncSession):
    lang = user.lang
    today = date.today()
    today_start = datetime(today.year, today.month, today.day)

    items_result = await session.execute(
        select(Item).where(Item.fetched_at >= today_start)
    )
    all_items = items_result.scalars().all()

    fetched = len(all_items)
    reviewed = sum(1 for i in all_items if i.status in ("approved", "published", "rejected"))
    published = sum(1 for i in all_items if i.status == "published")
    rejected = sum(1 for i in all_items if i.status == "rejected")

    lines = [
        t("stats_title", lang),
        t("stats_fetched", lang, n=fetched),
        t("stats_reviewed", lang, n=reviewed),
        t("stats_published", lang, n=published),
        t("stats_rejected", lang, n=rejected),
    ]

    events_result = await session.execute(
        select(EventLog).where(EventLog.ts >= today_start)
    )
    events = events_result.scalars().all()

    if events:
        lines.append(t("stats_per_user", lang))
        user_stats: dict[str, dict] = {}
        for ev in events:
            uname = ev.username or str(ev.user_id or "?")
            if uname not in user_stats:
                user_stats[uname] = {"approved": 0, "rejected": 0, "rewritten": 0}
            action_lower = (ev.action or "").lower()
            if "published" in action_lower or "approved" in action_lower:
                user_stats[uname]["approved"] += 1
            elif "rejected" in action_lower:
                user_stats[uname]["rejected"] += 1
            elif "rewrite" in action_lower:
                user_stats[uname]["rewritten"] += 1
        for uname, stats in user_stats.items():
            lines.append(t("stats_user_row", lang,
                           user=uname,
                           approved=stats["approved"],
                           rejected=stats["rejected"],
                           rewritten=stats["rewritten"]))

        lines.append(t("stats_per_channel", lang))
        channel_counts: dict[str, int] = {}
        for ev in events:
            if "published" in (ev.action or "").lower() and "→" in (ev.action or ""):
                ch_part = ev.action.split("→")[-1].strip()
                for ch_name in ch_part.split(","):
                    ch_name = ch_name.strip()
                    if ch_name:
                        channel_counts[ch_name] = channel_counts.get(ch_name, 0) + 1
        for ch_name, count in channel_counts.items():
            lines.append(t("stats_channel_row", lang, channel=ch_name, count=count))

    sources_result = await session.execute(select(Source).where(Source.active == True))
    sources = sources_result.scalars().all()
    if sources:
        lines.append(t("stats_per_source", lang))
        for src in sources[:5]:
            src_items = [i for i in all_items if i.source_id == src.id]
            dupes = fetched - len(src_items) if fetched > len(src_items) else 0
            lines.append(t("stats_source_row", lang,
                           source=src.url_or_handle[:25],
                           fetched=len(src_items),
                           dupes=dupes))

    if fetched == 0:
        lines.append(t("stats_no_data", lang))

    text = "\n".join(lines)
    kb = build_main_menu(lang)
    try:
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    except Exception:
        await callback.message.answer(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()
