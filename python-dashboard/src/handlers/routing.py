"""Routing Rules handler — map source topics to destination channel categories."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db import Channel, RoutingRule, Topic, User
from src.i18n import t
from src.keyboards.settings import (
    RoutingRuleCD, SettingsCD, TypeCategoryCD,
    build_routing_rules_list, build_routing_topic_picker,
)

logger = logging.getLogger(__name__)
router = Router()


class RoutingState(StatesGroup):
    type_category_src = State()   # typing a new category name for source step
    type_category_dst = State()   # typing a new category name for target step


# ── Helper ─────────────────────────────────────────────────────────────────────

async def _show_routing_menu(target, db_user: User, session: AsyncSession):
    lang = db_user.lang
    result = await session.execute(
        select(RoutingRule).where(RoutingRule.active == True)
    )
    rules = result.scalars().all()
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()

    def topic_name(tid: int) -> str:
        for tp in topics:
            if tp.id == tid:
                return tp.name_fa if lang == "fa" else tp.name_en
        return str(tid)

    if rules:
        rules_text = "\n".join(
            t("routing_rule_item", lang, src=topic_name(r.source_topic_id), dst=topic_name(r.target_channel_category_id))
            for r in rules
        )
    else:
        rules_text = t("routing_no_rules", lang)

    text = t("routing_rules_menu", lang, rules=rules_text)
    kb = build_routing_rules_list(list(rules), list(topics), lang)
    if isinstance(target, CallbackQuery):
        try:
            await target.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
        except Exception:
            await target.message.answer(text, reply_markup=kb, parse_mode="HTML")
        await target.answer()
    else:
        await target.answer(text, reply_markup=kb, parse_mode="HTML")


async def _get_or_create_topic(session: AsyncSession, name: str) -> Topic:
    """Find a topic by name (case-insensitive) or create a new one."""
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


# ── Routing menu entry ─────────────────────────────────────────────────────────

@router.callback_query(SettingsCD.filter(F.action == "routing_rules"))
async def cb_routing_menu(
    callback: CallbackQuery,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user or not db_user.has_permission("settings"):
        await callback.answer(t("no_permission", db_user.lang if db_user else "fa"), show_alert=True)
        return
    await state.clear()
    await _show_routing_menu(callback, db_user, session)


@router.callback_query(RoutingRuleCD.filter(F.action == "menu"))
async def cb_routing_menu_back(
    callback: CallbackQuery,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    await state.clear()
    await _show_routing_menu(callback, db_user, session)


# ── Add rule — step 1: pick source topic ──────────────────────────────────────

@router.callback_query(RoutingRuleCD.filter(F.action == "add"))
async def cb_routing_add_start(
    callback: CallbackQuery,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    await state.clear()
    lang = db_user.lang
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    kb = build_routing_topic_picker(list(topics), context="routing_src", lang=lang)
    await callback.message.answer(t("routing_pick_source_topic", lang), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


# ── Add rule — step 2: pick target channel category ───────────────────────────

@router.callback_query(RoutingRuleCD.filter(F.action == "pick_src"))
async def cb_routing_pick_src(
    callback: CallbackQuery,
    callback_data: RoutingRuleCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    src_tid = callback_data.src_tid
    await state.update_data(routing_src_tid=src_tid)
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    kb = build_routing_topic_picker(list(topics), context="routing_dst", lang=lang, src_tid=src_tid)
    await callback.message.answer(t("routing_pick_target_category", lang), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


# ── Add rule — save ────────────────────────────────────────────────────────────

@router.callback_query(RoutingRuleCD.filter(F.action == "pick_dst"))
async def cb_routing_pick_dst(
    callback: CallbackQuery,
    callback_data: RoutingRuleCD,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    lang = db_user.lang
    src_tid = callback_data.src_tid
    dst_tid = callback_data.rid  # rid carries the target topic id

    saved = await _save_routing_rule_db(src_tid, dst_tid, session)
    if not saved:
        await callback.answer(t("routing_rule_exists", lang), show_alert=True)
        return
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    def _tname(tid):
        for tp in topics:
            if tp.id == tid:
                return tp.name_fa if lang == "fa" else tp.name_en
        return str(tid)
    await callback.answer(t("routing_rule_saved", lang, src=_tname(src_tid), dst=_tname(dst_tid)), show_alert=True)
    await _show_routing_menu(callback, db_user, session)
    await state.clear()


async def _save_routing_rule_db(
    src_tid: int,
    dst_tid: int,
    session: AsyncSession,
) -> bool:
    """Save rule to DB. Returns True if saved, False if duplicate."""
    existing = await session.execute(
        select(RoutingRule).where(
            RoutingRule.source_topic_id == src_tid,
            RoutingRule.target_channel_category_id == dst_tid,
            RoutingRule.active == True,
        )
    )
    if existing.scalar_one_or_none():
        return False
    rule = RoutingRule(source_topic_id=src_tid, target_channel_category_id=dst_tid, active=True)
    session.add(rule)
    await session.commit()
    return True


# ── Delete rule ────────────────────────────────────────────────────────────────

@router.callback_query(RoutingRuleCD.filter(F.action == "delete"))
async def cb_routing_delete(
    callback: CallbackQuery,
    callback_data: RoutingRuleCD,
    db_user: User,
    session: AsyncSession,
):
    if not db_user:
        await callback.answer()
        return
    result = await session.execute(select(RoutingRule).where(RoutingRule.id == callback_data.rid))
    rule = result.scalar_one_or_none()
    if rule:
        rule.active = False
        await session.commit()
    await callback.answer(t("routing_rule_deleted", db_user.lang), show_alert=False)
    await _show_routing_menu(callback, db_user, session)


# ── TypeCategory in routing context ───────────────────────────────────────────

@router.callback_query(TypeCategoryCD.filter(F.context == "routing_src"))
async def cb_type_category_routing_src(
    callback: CallbackQuery,
    callback_data: TypeCategoryCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.set_state(RoutingState.type_category_src)
    await callback.message.answer(t("type_category_prompt", db_user.lang))
    await callback.answer()


@router.callback_query(TypeCategoryCD.filter(F.context == "routing_dst"))
async def cb_type_category_routing_dst(
    callback: CallbackQuery,
    callback_data: TypeCategoryCD,
    state: FSMContext,
    db_user: User,
):
    if not db_user:
        await callback.answer()
        return
    await state.update_data(routing_src_tid=callback_data.ref_id)
    await state.set_state(RoutingState.type_category_dst)
    await callback.message.answer(t("type_category_prompt", db_user.lang))
    await callback.answer()


@router.message(RoutingState.type_category_src)
async def handle_type_category_routing_src(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    lang = db_user.lang
    name = message.text.strip()
    topic = await _get_or_create_topic(session, name)
    await message.answer(t("category_created", lang, name=name))
    await state.update_data(routing_src_tid=topic.id)
    topics_res = await session.execute(select(Topic))
    topics = topics_res.scalars().all()
    kb = build_routing_topic_picker(list(topics), context="routing_dst", lang=lang, src_tid=topic.id)
    await message.answer(t("routing_pick_target_category", lang), reply_markup=kb, parse_mode="HTML")
    await state.set_state(None)


@router.message(RoutingState.type_category_dst)
async def handle_type_category_routing_dst(
    message: Message,
    state: FSMContext,
    db_user: User,
    session: AsyncSession,
):
    lang = db_user.lang
    name = message.text.strip()
    topic = await _get_or_create_topic(session, name)
    await message.answer(t("category_created", lang, name=name))
    data = await state.get_data()
    src_tid = data.get("routing_src_tid", 0)
    saved = await _save_routing_rule_db(src_tid, topic.id, session)
    if not saved:
        await message.answer(t("routing_rule_exists", lang))
    else:
        topics_res = await session.execute(select(Topic))
        topics = topics_res.scalars().all()
        def _tname(tid):
            for tp in topics:
                if tp.id == tid:
                    return tp.name_fa if lang == "fa" else tp.name_en
            return str(tid)
        await message.answer(t("routing_rule_saved", lang, src=_tname(src_tid), dst=_tname(topic.id)))
    await state.clear()
    await _show_routing_menu(message, db_user, session)
