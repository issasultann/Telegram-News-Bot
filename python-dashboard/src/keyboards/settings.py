"""Settings section keyboard builders."""
from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData

from src.i18n import t


# ── Callback data ──────────────────────────────────────────────────────────────

class SettingsCD(CallbackData, prefix="scfg"):
    action: str
    val: str = ""


class PermToggleCD(CallbackData, prefix="ptog"):
    uid: int
    section: str


class ChanPermCD(CallbackData, prefix="cprm"):
    uid: int
    cid: int


class ChannelCRUDCD(CallbackData, prefix="chcr"):
    action: str  # edit | delete | confirm_delete
    cid: int


class SourceCRUDCD(CallbackData, prefix="srcr"):
    action: str
    sid: int


class TopicCRUDCD(CallbackData, prefix="tcr"):
    action: str
    tid: int


class SourceTypeSelectCD(CallbackData, prefix="stsel"):
    stype: str


class ThresholdCD(CallbackData, prefix="thr"):
    delta: int


class IntervalCD(CallbackData, prefix="intv"):
    minutes: int


class LangCD(CallbackData, prefix="lng"):
    lang: str


class WatermarkCD(CallbackData, prefix="wm"):
    action: str  # menu | upload | toggle | remove | pos
    cid: int
    val: str = ""  # pos: TL/TR/BL/BR/C


class ChannelCategoryCD(CallbackData, prefix="chcat"):
    tid: int  # topic id; 0 = skip / no category


class SourceCategoryCD(CallbackData, prefix="srccat"):
    tid: int  # topic id; 0 = skip / no category


class TargetChPickCD(CallbackData, prefix="tgchpk"):
    cid: int  # Channel.id to toggle; 0 = confirm/done


class ChannelEditFieldCD(CallbackData, prefix="chedf"):
    field: str  # name | tag | sig | emoji1 | emoji2 | emoji3
    cid: int


class ChannelEditCatCD(CallbackData, prefix="checatcd"):
    cid: int   # Channel.id being edited
    tid: int   # Topic.id; 0 = clear category


class RoutingRuleCD(CallbackData, prefix="rr"):
    action: str  # menu | add | delete | pick_src | pick_dst
    rid: int = 0      # RoutingRule.id for delete
    src_tid: int = 0  # source topic id (carry through add flow)


class TypeCategoryCD(CallbackData, prefix="typcat"):
    context: str  # channel_add | channel_edit | source_add | routing_src | routing_dst
    ref_id: int = 0   # Channel.id for channel_edit; src_tid for routing_dst


# ── Settings main menu ─────────────────────────────────────────────────────────

def build_settings_menu(lang: str = "fa", auto_fa: bool = False) -> InlineKeyboardMarkup:
    def btn(key: str, action: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=t(key, lang),
            callback_data=SettingsCD(action=action).pack(),
        )
    from src.keyboards.main_menu import back_to_main_btn
    state_label = "✅ ON" if auto_fa else "❌ OFF"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=t("btn_auto_translate_fa", lang, state=state_label),
            callback_data=SettingsCD(action="toggle_auto_fa").pack(),
        )],
        [btn("btn_master_prompt", "master_prompt")],
        [btn("btn_api_keys", "api_keys")],
        [btn("btn_users_perms", "users")],
        [btn("btn_channels_cfg", "channels")],
        [btn("btn_sources_cfg", "sources")],
        [btn("btn_topics_cfg", "topics")],
        [btn("btn_routing_rules", "routing_rules")],
        [btn("btn_dup_threshold", "threshold")],
        [btn("btn_log_channel", "log_channel")],
        [btn("btn_scheduler_interval", "interval")],
        [btn("btn_language", "language")],
        [back_to_main_btn(lang)],
    ])


# ── API keys menu ──────────────────────────────────────────────────────────────

def build_api_menu(bot_token_set: bool, groq_set: bool, tw_set: bool, model: str, lang: str = "fa") -> InlineKeyboardMarkup:
    on = "✅"
    off = "❌"

    def btn(key: str, action: str, **fmt) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=t(key, lang, **fmt),
            callback_data=SettingsCD(action=action).pack(),
        )

    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="settings").pack())
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("btn_set_bot_token", "set_bot_token", status=on if bot_token_set else off)],
        [btn("btn_set_groq_key", "set_groq_key", status=on if groq_set else off)],
        [btn("btn_set_twitter_key", "set_twitter_key", status=on if tw_set else off)],
        [btn("btn_set_translation_model", "set_trans_model", model=model or "default")],
        [back],
    ])


# ── Translation model selector ─────────────────────────────────────────────────

def build_translation_model_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:
    models = [
        ("llama-3.1-8b-instant", "llama-3.1-8b-instant"),
        ("llama-3.3-70b-versatile", "llama-3.3-70b-versatile"),
        ("mixtral-8x7b-32768", "mixtral-8x7b-32768"),
        ("gemma2-9b-it", "gemma2-9b-it"),
    ]
    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="api_keys").pack())
    rows = [[InlineKeyboardButton(
        text=m[0],
        callback_data=SettingsCD(action="save_trans_model", val=m[1]).pack(),
    )] for m in models]
    rows.append([back])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Permission toggles ─────────────────────────────────────────────────────────

def build_user_perms_keyboard(target_uid: int, current_sections: list, all_channel_ids: list, lang: str = "fa") -> InlineKeyboardMarkup:
    on = t("perm_on", lang)
    off = t("perm_off", lang)
    SECTIONS = ["review", "channels", "statistics", "settings", "sources"]
    KEYS = ["btn_perm_review", "btn_perm_channels", "btn_perm_statistics", "btn_perm_settings", "btn_perm_sources"]

    rows = []
    for section, key in zip(SECTIONS, KEYS):
        status = on if section in current_sections else off
        rows.append([InlineKeyboardButton(
            text=t(key, lang, status=status),
            callback_data=PermToggleCD(uid=target_uid, section=section).pack(),
        )])

    rows.append([InlineKeyboardButton(
        text=t("btn_assign_channels", lang),
        callback_data=SettingsCD(action=f"assign_channels_{target_uid}").pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="users").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Channel CRUD list ──────────────────────────────────────────────────────────

def build_channels_list(channels: list, lang: str = "fa") -> InlineKeyboardMarkup:
    rows = []
    for ch in channels:
        wm_icon = "🖼✅" if getattr(ch, "watermark_enabled", False) and ch.watermark_data else "🖼"
        rows.append([
            InlineKeyboardButton(text=ch.name, callback_data=ChannelCRUDCD(action="edit", cid=ch.id).pack()),
            InlineKeyboardButton(text=wm_icon, callback_data=WatermarkCD(action="menu", cid=ch.id).pack()),
            InlineKeyboardButton(text="🗑", callback_data=ChannelCRUDCD(action="delete", cid=ch.id).pack()),
        ])
    rows.append([InlineKeyboardButton(
        text=t("btn_add_channel", lang),
        callback_data=SettingsCD(action="add_channel").pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="settings").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_watermark_menu(channel, lang: str = "fa") -> InlineKeyboardMarkup:
    """Watermark management menu for a single channel."""
    has_data = bool(getattr(channel, "watermark_data", None))
    enabled = bool(getattr(channel, "watermark_enabled", False))
    pos = getattr(channel, "watermark_pos", "BR") or "BR"

    on = "✅"
    off = "❌"
    rows = []

    # Toggle (only meaningful if a watermark is uploaded)
    if has_data:
        toggle_text = f"{on if enabled else off} {t('wm_toggle', lang)}"
        rows.append([InlineKeyboardButton(
            text=toggle_text,
            callback_data=WatermarkCD(action="toggle", cid=channel.id).pack(),
        )])

    # Upload / replace button
    rows.append([InlineKeyboardButton(
        text=t("wm_replace" if has_data else "wm_upload", lang),
        callback_data=WatermarkCD(action="upload", cid=channel.id).pack(),
    )])

    # Position selector — 5 buttons in cross layout (TL TR / C / BL BR)
    if has_data:
        def pbtn(code: str, label: str) -> InlineKeyboardButton:
            mark = "🟢 " if pos == code else ""
            return InlineKeyboardButton(
                text=mark + label,
                callback_data=WatermarkCD(action="pos", cid=channel.id, val=code).pack(),
            )
        rows.append([pbtn("TL", t("wm_pos_tl", lang)), pbtn("TR", t("wm_pos_tr", lang))])
        rows.append([pbtn("C", t("wm_pos_c", lang))])
        rows.append([pbtn("BL", t("wm_pos_bl", lang)), pbtn("BR", t("wm_pos_br", lang))])

        rows.append([InlineKeyboardButton(
            text=t("wm_remove", lang),
            callback_data=WatermarkCD(action="remove", cid=channel.id).pack(),
        )])

    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="channels").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Category pickers ──────────────────────────────────────────────────────────

def build_category_picker_for_channel(topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    """Inline topic keyboard shown during channel add/edit — category step."""
    rows = [
        [InlineKeyboardButton(text=t("btn_skip", lang), callback_data=ChannelCategoryCD(tid=0).pack())],
        [InlineKeyboardButton(text=t("btn_type_category", lang), callback_data=TypeCategoryCD(context="channel_add").pack())],
    ]
    for tp in topics:
        name = tp.name_fa if lang == "fa" else tp.name_en
        rows.append([InlineKeyboardButton(text=name, callback_data=ChannelCategoryCD(tid=tp.id).pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_category_picker_for_source(topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    """Inline topic keyboard shown during source add — category step."""
    rows = [
        [InlineKeyboardButton(text=t("btn_skip", lang), callback_data=SourceCategoryCD(tid=0).pack())],
        [InlineKeyboardButton(text=t("btn_type_category", lang), callback_data=TypeCategoryCD(context="source_add").pack())],
    ]
    for tp in topics:
        name = tp.name_fa if lang == "fa" else tp.name_en
        rows.append([InlineKeyboardButton(text=name, callback_data=SourceCategoryCD(tid=tp.id).pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_target_channels_picker(channels: list, selected_ids: list, lang: str = "fa") -> InlineKeyboardMarkup:
    """Multi-select keyboard: tick output channels for a source, then Confirm."""
    rows = []
    for ch in channels:
        icon = "✅ " if ch.id in selected_ids else "☐ "
        rows.append([InlineKeyboardButton(
            text=icon + ch.name,
            callback_data=TargetChPickCD(cid=ch.id).pack(),
        )])
    rows.append([InlineKeyboardButton(
        text=t("btn_confirm_target_channels", lang),
        callback_data=TargetChPickCD(cid=0).pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_channel_edit_menu(channel, topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    """Edit menu showing each field of a channel with a button to change it."""
    cat_name = "—"
    for tp in topics:
        if tp.id == getattr(channel, "category_id", None):
            cat_name = tp.name_fa if lang == "fa" else tp.name_en
            break

    def ef(field: str, label: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(
            text=label,
            callback_data=ChannelEditFieldCD(field=field, cid=channel.id).pack(),
        )

    return InlineKeyboardMarkup(inline_keyboard=[
        [ef("name",   f"{t('btn_edit_name', lang)}: {channel.name}")],
        [ef("tag",    f"{t('btn_edit_tag', lang)}: {channel.tag}")],
        [ef("sig",    f"{t('btn_edit_sig', lang)}: {channel.signature or '—'}")],
        [ef("emoji1", f"{t('btn_edit_emoji1', lang)}: {channel.first_emoji or '—'}"),
         ef("emoji2", f"{t('btn_edit_emoji2', lang)}: {channel.mid_emoji or '—'}"),
         ef("emoji3", f"{t('btn_edit_emoji3', lang)}: {channel.end_emoji or '—'}")],
        [ef("category", f"{t('btn_edit_category', lang)}: {cat_name}")],
        [InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="channels").pack())],
    ])


def build_edit_channel_category(topics: list, cid: int, lang: str = "fa") -> InlineKeyboardMarkup:
    """Category picker during channel edit (uses ChannelEditCatCD)."""
    rows = [
        [InlineKeyboardButton(text=t("btn_skip", lang), callback_data=ChannelEditCatCD(cid=cid, tid=0).pack())],
        [InlineKeyboardButton(text=t("btn_type_category", lang), callback_data=TypeCategoryCD(context="channel_edit", ref_id=cid).pack())],
    ]
    for tp in topics:
        name = tp.name_fa if lang == "fa" else tp.name_en
        rows.append([InlineKeyboardButton(text=name, callback_data=ChannelEditCatCD(cid=cid, tid=tp.id).pack())])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_routing_rules_list(rules: list, topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    """List all routing rules with delete buttons + Add Rule button."""
    def topic_name(tid: int) -> str:
        for tp in topics:
            if tp.id == tid:
                return tp.name_fa if lang == "fa" else tp.name_en
        return str(tid)

    rows = []
    for rule in rules:
        src = topic_name(rule.source_topic_id)
        dst = topic_name(rule.target_channel_category_id)
        rows.append([InlineKeyboardButton(
            text=f"🗑 {src} → {dst}",
            callback_data=RoutingRuleCD(action="delete", rid=rule.id).pack(),
        )])
    rows.append([InlineKeyboardButton(
        text=t("btn_add_routing_rule", lang),
        callback_data=RoutingRuleCD(action="add").pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="settings").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_routing_topic_picker(topics: list, context: str, lang: str = "fa", src_tid: int = 0) -> InlineKeyboardMarkup:
    """Pick a topic for routing rule creation (source or destination step)."""
    rows = []
    for tp in topics:
        name = tp.name_fa if lang == "fa" else tp.name_en
        if context == "routing_src":
            cd = RoutingRuleCD(action="pick_src", src_tid=tp.id).pack()
        else:
            cd = RoutingRuleCD(action="pick_dst", src_tid=src_tid, rid=tp.id).pack()
        rows.append([InlineKeyboardButton(text=name, callback_data=cd)])
    rows.append([InlineKeyboardButton(
        text=t("btn_type_category", lang),
        callback_data=TypeCategoryCD(context=context, ref_id=src_tid).pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=RoutingRuleCD(action="menu").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Source CRUD list ───────────────────────────────────────────────────────────

def build_sources_list(sources: list, lang: str = "fa") -> InlineKeyboardMarkup:
    rows = []
    for src in sources:
        label = f"[{src.type}] {src.url_or_handle[:30]}"
        rows.append([
            InlineKeyboardButton(text=label, callback_data=SourceCRUDCD(action="view", sid=src.id).pack()),
            InlineKeyboardButton(text="🗑", callback_data=SourceCRUDCD(action="delete", sid=src.id).pack()),
        ])
    rows.append([InlineKeyboardButton(
        text=t("btn_add_source", lang),
        callback_data=SettingsCD(action="add_source").pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="settings").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Source type selector (for adding source) ───────────────────────────────────

def build_source_type_selector(lang: str = "fa") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=t("btn_source_website", lang),
            callback_data=SourceTypeSelectCD(stype="website").pack(),
        )],
        [InlineKeyboardButton(
            text=t("btn_source_twitter", lang),
            callback_data=SourceTypeSelectCD(stype="twitter").pack(),
        )],
        [InlineKeyboardButton(
            text=t("btn_source_channel", lang),
            callback_data=SourceTypeSelectCD(stype="channel").pack(),
        )],
        [InlineKeyboardButton(
            text=t("btn_back", lang),
            callback_data=SettingsCD(action="sources").pack(),
        )],
    ])


# ── Topics CRUD list ───────────────────────────────────────────────────────────

def build_topics_list(topics: list, lang: str = "fa") -> InlineKeyboardMarkup:
    rows = []
    for tp in topics:
        name = tp.name_fa if lang == "fa" else tp.name_en
        rows.append([
            InlineKeyboardButton(text=name, callback_data=TopicCRUDCD(action="view", tid=tp.id).pack()),
            InlineKeyboardButton(text="🗑", callback_data=TopicCRUDCD(action="delete", tid=tp.id).pack()),
        ])
    rows.append([InlineKeyboardButton(
        text=t("btn_add_topic", lang),
        callback_data=SettingsCD(action="add_topic").pack(),
    )])
    rows.append([InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=SettingsCD(action="settings").pack(),
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ── Duplicate threshold ────────────────────────────────────────────────────────

def build_threshold_keyboard(current: int, lang: str = "fa") -> InlineKeyboardMarkup:
    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="settings").pack())
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=t("btn_decrease", lang), callback_data=ThresholdCD(delta=-5).pack()),
            InlineKeyboardButton(text=f"{current}%", callback_data="noop"),
            InlineKeyboardButton(text=t("btn_increase", lang), callback_data=ThresholdCD(delta=5).pack()),
        ],
        [back],
    ])


# ── Scheduler interval ─────────────────────────────────────────────────────────

def build_interval_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:
    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="settings").pack())
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=t("btn_interval_5", lang), callback_data=IntervalCD(minutes=5).pack()),
            InlineKeyboardButton(text=t("btn_interval_10", lang), callback_data=IntervalCD(minutes=10).pack()),
        ],
        [
            InlineKeyboardButton(text=t("btn_interval_15", lang), callback_data=IntervalCD(minutes=15).pack()),
            InlineKeyboardButton(text=t("btn_interval_30", lang), callback_data=IntervalCD(minutes=30).pack()),
        ],
        [back],
    ])


# ── Language picker ────────────────────────────────────────────────────────────

def build_language_keyboard(lang: str = "fa") -> InlineKeyboardMarkup:
    back = InlineKeyboardButton(text=t("btn_back", lang), callback_data=SettingsCD(action="settings").pack())
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=t("btn_lang_fa", lang), callback_data=LangCD(lang="fa").pack()),
            InlineKeyboardButton(text=t("btn_lang_en", lang), callback_data=LangCD(lang="en").pack()),
        ],
        [back],
    ])


# ── Confirm delete ─────────────────────────────────────────────────────────────

def build_confirm_delete(kind: str, item_id: int, lang: str = "fa") -> InlineKeyboardMarkup:
    if kind == "channel":
        yes_cd = ChannelCRUDCD(action="confirm_delete", cid=item_id).pack()
        back_cd = SettingsCD(action="channels").pack()
    elif kind == "source":
        yes_cd = SourceCRUDCD(action="confirm_delete", sid=item_id).pack()
        back_cd = SettingsCD(action="sources").pack()
    else:
        yes_cd = TopicCRUDCD(action="confirm_delete", tid=item_id).pack()
        back_cd = SettingsCD(action="topics").pack()

    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=t("btn_yes_delete", lang), callback_data=yes_cd),
            InlineKeyboardButton(text=t("btn_no", lang), callback_data=back_cd),
        ],
    ])
