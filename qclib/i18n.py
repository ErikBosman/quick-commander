"""Translations.

The code contains the English texts; lang_xx.py maps them to another language. T(text)
looks one up when it is shown, never at import, so switching language works at once. A
missing translation simply shows the English text. The tests check that every language
is complete and uses the same {0} placeholders.
"""

import importlib

LANGUAGES = {
    "en": "English",
    "nl": "Nederlands",
    "es": "Español",
    "fr": "Français",
    "de": "Deutsch",
    "pt": "Português",
    "id": "Bahasa Indonesia",
    "ru": "Русский",
    "zh": "中文",
    "ja": "日本語",
    "hi": "हिन्दी",
    "ar": "العربية",
}
THOUSANDS = {"en": ",", "zh": ",", "ja": ",", "hi": ",", "ar": ",", "fr": " ", "ru": " "}
DATES = {"en": "%Y-%m-%d", "nl": "%d-%m-%Y", "de": "%d.%m.%Y", "ru": "%d.%m.%Y", "zh": "%Y/%m/%d", "ja": "%Y/%m/%d"}
_state = {"lang": "en", "text": {}}


def use(code):
    """Switch language; unknown codes fall back to English."""
    code = code if code in LANGUAGES else "en"
    _state["lang"] = code
    _state["text"] = {} if code == "en" else importlib.import_module(f".lang_{code}", __package__).TEXT


def current():
    return _state["lang"]


def thousands():
    return THOUSANDS.get(_state["lang"], ".")


def date_format():
    return DATES.get(_state["lang"], "%d/%m/%Y")


def T(text):
    """Translate a source text. A leading ~ marks a short function key label."""
    return _state["text"].get(text) or text.removeprefix("~")
