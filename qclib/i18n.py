"""Translations.

The code contains the English texts themselves, not codes such as MSG_COPY: that keeps
the code readable, and there is always something to show. Every other language is a file
lang_xx.py with one dictionary, TEXT, that maps the English text to the translation.

T(text) looks a text up at the moment it is shown, never at import. That is why switching
language works at once, without a restart. A missing translation simply shows the English
text. For the same reason, tables that are made at import (menus of modes, themes, help)
hold the English texts, and the code that shows them calls T().

Texts with values in them use numbered marks, "Copy {0} items to:", which are filled in
after translating: T("Copy {0} items to:").format(n). Numbers let a translation put the
values in another order. An f-string would not work: it is filled in before T() sees it.

The tests check that every language is complete, has no left-over texts, uses the same marks
and keeps the short labels short. They can't check whether a translation is right: all of them
were made by AI, and mistakes are possible.

To add a language: make lang_xx.py, and add the code to LANGUAGES and, if needed, to THOUSANDS
and DATES. The tests also ask for a quick guide, docs/quick/xx.md.
"""

import importlib

# Code -> name in the language itself, so that people recognise their own language in the list even
# when the present one means nothing to them. A variant has the country after the code, as in pt_BR;
# the code is also the last part of the file name, lang_pt_BR.py. The order is the order of the menu.
LANGUAGES = {
    "en": "English",
    "nl": "Nederlands",
    "fy": "Frysk",
    "gos": "Grunnegs",
    "es": "Español",
    "es_AR": "Español (Argentina)",
    "fr": "Français",
    "de": "Deutsch",
    "it": "Italiano",
    "pt": "Português",
    "pt_BR": "Português (Brasil)",
    "pl": "Polski",
    "tr": "Türkçe",
    "id": "Bahasa Indonesia",
    "vi": "Tiếng Việt",
    "ru": "Русский",
    "uk": "Українська",
    "zh": "中文",
    "ja": "日本語",
    "ko": "한국어",
    "hi": "हिन्दी",
    "ar": "العربية",
    "tlh": "tlhIngan Hol",
}
# How each language writes numbers and dates. One that is not named here gets 1.000 and 31/12/2026.
THOUSANDS = dict.fromkeys(("en", "zh", "ja", "ko", "hi", "ar"), ",")
THOUSANDS |= dict.fromkeys(("fr", "pl", "pt", "ru", "uk"), " ")
# Patterns for time.strftime(); see date_format().
DATES = {
    **dict.fromkeys(("en", "ko"), "%Y-%m-%d"),
    **dict.fromkeys(("zh", "ja"), "%Y/%m/%d"),
    **dict.fromkeys(("de", "pl", "tr", "ru", "uk"), "%d.%m.%Y"),
    **dict.fromkeys(("nl", "fy", "gos"), "%d-%m-%Y"),
}
# The present language and its dictionary. A dictionary that is changed, instead of two global
# variables, so that no function needs a `global` statement.
_state = {"lang": "en", "text": {}}


def use(code):
    """Switch to the language with this code; unknown codes fall back to English.

    The language file is only imported here, so starting QC reads one dictionary at most.
    The unknown code can come from a settings file that was edited by hand.
    """
    code = code if code in LANGUAGES else "en"
    _state["lang"] = code
    _state["text"] = {} if code == "en" else importlib.import_module(f".lang_{code}", __package__).TEXT


def current():
    """Code of the language in use, such as "nl"."""
    return _state["lang"]


def thousands():
    """The character between groups of three digits in large numbers."""
    return THOUSANDS.get(_state["lang"], ".")


def date_format():
    """Pattern for time.strftime() that writes a full date the way this language does."""
    return DATES.get(_state["lang"], "%d/%m/%Y")


def T(text):
    """Translate a source text.

    A leading ~ marks a short label in the function key bar. Those are separate entries,
    because the word on a key has only a few columns, while the same English word may appear
    elsewhere with more room ("~Copy" and "Copy"). For a text without a translation, the ~
    is removed, so English needs no dictionary at all.

    `or` instead of a default also covers an empty translation.
    """
    return _state["text"].get(text) or text.removeprefix("~")
