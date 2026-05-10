"""Internationalisation helper — t(key, lang, **kwargs) returns a formatted string."""
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass


def t(key: str, lang: str = "fa", **kwargs) -> str:
    """Look up key in the correct language dict and format with kwargs."""
    if lang == "en":
        from src.i18n.en import STRINGS
    else:
        from src.i18n.fa import STRINGS

    text = STRINGS.get(key, "")
    if not text:
        from src.i18n.en import STRINGS as EN
        text = EN.get(key, f"[{key}]")

    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, ValueError):
            pass
    return text
