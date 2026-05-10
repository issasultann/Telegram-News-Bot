"""Main menu keyboard builders."""
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters.callback_data import CallbackData

from src.i18n import t


class MenuCallback(CallbackData, prefix="menu"):
    action: str


def build_main_menu(lang: str = "fa") -> InlineKeyboardMarkup:
    """5-button main menu as per spec."""
    def btn(key: str, action: str) -> InlineKeyboardButton:
        return InlineKeyboardButton(text=t(key, lang), callback_data=MenuCallback(action=action).pack())

    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("btn_review", "review")],
        [btn("btn_channels", "channels")],
        [btn("btn_statistics", "statistics")],
        [btn("btn_settings", "settings")],
        [btn("btn_sources", "sources")],
    ])


def back_to_main_btn(lang: str = "fa") -> InlineKeyboardButton:
    return InlineKeyboardButton(
        text=t("btn_back", lang),
        callback_data=MenuCallback(action="main").pack(),
    )
