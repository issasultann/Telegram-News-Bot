"""Review flow keyboard builders — source/topic selectors, review card, channel picker."""
from __future__ import annotations
from typing import List

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData

from src.i18n import t


# ── Callback data types ────────────────────────────────────────────────────────

class SourceTypeCD(CallbackData, prefix="stype"):
    stype: str  # all | twitter | website | channel


class TopicCD(CallbackData, prefix="tpick"):
    tid: int    # 0 = all


class ReviewActionCD(CallbackData, prefix="ra"):
    action: str  # ap|ap_cat|nm|rj|rw|sl|ig|ct|sc|tr
    iid: int     # item id


class RewriteTypeCD(CallbackData, prefix="rwt"):
    rtype: str  # ol|fo|cu
    iid: int


class ChannelPickCD(CallbackData, prefix="cpick"):
    cid: int        # channel id; 0 = all
    no_media: int   # 0 or 1


class CategoryPickCD(CallbackData, prefix="catpick"):
    cat_id: int  # topic id used as category


class ScreenshotPickCD(CallbackData, prefix="scpck"):
    cid: int  # channel id; 0 = all user's channels
    iid: int  # item id


# ── Source type selector ───────────────────────────────────────────────────────

def build_source_type_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:
    def btn(key: str, stype: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=t(key, lang),
            callback_data=SourceTypeCD(stype=stype).pack(),
        )
    from src.keyboards.main_menu import back_to_main_btn
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("btn_all_sources", "all")],
        [btn("btn_twitter", "twitter"), btn("btn_website", "website")],
        [btn("btn_channel", "channel")],
        [back_to_main_btn(lang)],
    ])


# ── Topic selector ─────────────────────────────────────────────────────────────

def build_topic_keyboard(topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(
        text=t("btn_all_topics", lang),
        callback_data=TopicCD(tid=0).pack(),
    )]]
    row = []
    for topic in topics:
        name = topic.name_fa if lang == "fa" else topic.name_en
        btn = InlineKeyboardButton(
            text=name,
            callback_data=TopicCD(tid=topic.id).pack(),
        )
        row.append(btn)
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    from src.keyboards.main_menu import back_to_main_btn
    rows.append([back_to_main_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Review card action buttons ─────────────────────────────────────────────────

def build_review_keyboard(item_id: int, source_type: str, lang: str = "fa") -> InlineKeyboardMarkup:
    def ra(key: str, action: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=t(key, lang),
            callback_data=ReviewActionCD(action=action, iid=item_id).pack(),
        )

    rows = [
        [ra("btn_approve", "ap"), ra("btn_approve_category", "ap_cat")],
        [ra("btn_publish_no_media", "nm"), ra("btn_reject", "rj")],
        [ra("btn_translate_persian", "tr"), ra("btn_rewrite", "rw")],
        [ra("btn_source_link", "sl"), ra("btn_custom_text", "ct")],
    ]
    if source_type == "twitter":
        rows.append([ra("btn_ignore_source", "ig"), ra("btn_screenshot", "sc")])
    else:
        rows.append([ra("btn_screenshot", "sc")])

    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── AI Rewrite type selector ───────────────────────────────────────────────────

def build_rewrite_keyboard(item_id: int, lang: str = "fa") -> InlineKeyboardMarkup:
    def rw(key: str, rtype: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=t(key, lang),
            callback_data=RewriteTypeCD(rtype=rtype, iid=item_id).pack(),
        )
    back = InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=ReviewActionCD(action="back_review", iid=item_id).pack(),
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [rw("btn_rewrite_oneliner", "ol")],
        [rw("btn_rewrite_formal", "fo"), rw("btn_rewrite_custom", "cu")],
        [back],
    ])


def build_translate_confirm_keyboard(item_id: int, lang: str = "fa") -> InlineKeyboardMarkup:
    """Shown after Persian translation — approve or go back to card."""
    back = InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=ReviewActionCD(action="back_review", iid=item_id).pack(),
    )
    approve = InlineKeyboardButton(
        text=t("btn_approve", lang),
        callback_data=ReviewActionCD(action="ap", iid=item_id).pack(),
    )
    return InlineKeyboardMarkup(inline_keyboard=[[approve, back]])


# ── Channel picker ─────────────────────────────────────────────────────────────

def build_channel_picker(channels: list, lang: str = "fa", no_media: bool = False) -> InlineKeyboardMarkup:
    nm_flag = 1 if no_media else 0
    rows = [[InlineKeyboardButton(
        text=t("btn_publish_all", lang),
        callback_data=ChannelPickCD(cid=0, no_media=nm_flag).pack(),
    )]]
    for ch in channels:
        rows.append([InlineKeyboardButton(
            text=ch.name,
            callback_data=ChannelPickCD(cid=ch.id, no_media=nm_flag).pack(),
        )])
    from src.keyboards.main_menu import back_to_main_btn
    rows.append([back_to_main_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_screenshot_channel_picker(channels: list, item_id: int, lang: str = "fa") -> InlineKeyboardMarkup:
    """Channel picker shown beneath a captured screenshot.

    Used by the 'Send with Screenshot' flow to publish the rendered page
    image (already uploaded once to Telegram) to one or all of the user's
    channels.
    """
    rows = [[InlineKeyboardButton(
        text=t("btn_publish_all", lang),
        callback_data=ScreenshotPickCD(cid=0, iid=item_id).pack(),
    )]]
    for ch in channels:
        rows.append([InlineKeyboardButton(
            text=ch.name,
            callback_data=ScreenshotPickCD(cid=ch.id, iid=item_id).pack(),
        )])
    from src.keyboards.main_menu import back_to_main_btn
    rows.append([back_to_main_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Category picker ────────────────────────────────────────────────────────────

def build_category_picker(categories: list, lang: str = "fa") -> InlineKeyboardMarkup:
    rows = []
    for topic in categories:
        name = topic.name_fa if lang == "fa" else topic.name_en
        rows.append([InlineKeyboardButton(
            text=name,
            callback_data=CategoryPickCD(cat_id=topic.id).pack(),
        )])
    from src.keyboards.main_menu import back_to_main_btn
    rows.append([back_to_main_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── No items ───────────────────────────────────────────────────────────────────

def build_no_items_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:
    from src.keyboards.main_menu import back_to_main_btn
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=t("btn_check_again", lang),
            callback_data=SourceTypeCD(stype="__recheck__").pack(),
        )],
        [back_to_main_btn(lang)],
    ])
