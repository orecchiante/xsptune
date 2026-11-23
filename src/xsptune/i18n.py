"""Translations shared by the command line and the GUI.

Catalogs live in ``xsptune/locales/<lang>.json`` as ``{"English source text": "translation"}``.
Missing entries fall back to English, so a partial translation is always safe. The language is, in order:
``set_language()`` (the ``--lang`` option or the GUI menu), ``XSPTUNE_LANG``, the setting saved with
``xsptune language <code>`` (``settings.json`` in the workspace folder), the usual locale variables and,
on macOS, the system preference.
To add a language, copy ``es.json`` to ``<code>.json`` and translate the values (see CONTRIBUTING.md).
"""
from __future__ import annotations

import json
import locale
import os
import subprocess
import sys
from functools import lru_cache
from importlib import resources

FALLBACK = "en"

# Native names, used in menus. Add an entry when adding a catalog.
NAMES = {
    "en": "English",
    "zh": "中文（简体）",
    "hi": "हिन्दी",
    "es": "Español",
    "ar": "العربية",
    "fr": "Français",
    "bn": "বাংলা",
    "pt": "Português",
    "ru": "Русский",
    "id": "Bahasa Indonesia",
}
RTL = {"ar"}

_override: str | None = None
_resolved: tuple[str, str] | None = None     # (code, source)


def available() -> list[str]:
    files = resources.files("xsptune").joinpath("locales")
    return sorted([FALLBACK] + [p.name[:-5] for p in files.iterdir() if p.name.endswith(".json")])


def name(code: str) -> str:
    return NAMES.get(code, code)


def _settings_path():
    from .workspace import home
    return home() / "settings.json"


def saved_language() -> str | None:
    try:
        value = json.loads(_settings_path().read_text(encoding="utf-8")).get("language")
    except (OSError, ValueError, AttributeError):
        return None
    return value if isinstance(value, str) and value else None


def save_language(code: str | None) -> None:
    """Remember ``code`` for future runs (``None`` = follow the system again)."""
    from .workspace import private_write
    path = _settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    if code:
        data["language"] = code
    else:
        data.pop("language", None)
    private_write(path, (json.dumps(data, indent=2) + "\n").encode("utf-8"))
    reload()


def set_language(code: str | None) -> None:
    """Use ``code`` for the rest of this process (``None`` = normal resolution)."""
    global _override
    _override = code
    reload()


def reload() -> None:
    global _resolved
    _resolved = None


def _system_language() -> str:
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "")
        if value and value not in ("C", "POSIX", "C.UTF-8"):
            return value
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True, timeout=2).stdout
            first = out.replace("(", "").split(",")[0].strip().strip('"')
            if first:
                return first
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        return locale.getlocale()[0] or FALLBACK
    except ValueError:
        return FALLBACK


def match(value: str) -> str | None:
    """Map a locale such as ``es_CL.UTF-8`` or ``zh-Hans-CN`` to an available catalog."""
    raw = value.split(":")[0].split(".")[0].replace("-", "_")
    langs = available()
    if raw in langs:
        return raw
    base = raw.split("_")[0].lower()
    return base if base in langs else None


def resolve() -> tuple[str, str]:
    """Return ``(code, source)``; source is one of option, env, saved, system."""
    global _resolved
    if _resolved is None:
        for source, value in (("option", _override), ("env", os.environ.get("XSPTUNE_LANG")),
                              ("saved", saved_language())):
            if value and match(value):
                _resolved = (match(value), source)
                break
        else:
            _resolved = (match(_system_language()) or FALLBACK, "system")
    return _resolved


def language() -> str:
    return resolve()[0]


def is_rtl() -> bool:
    return language() in RTL


@lru_cache(maxsize=None)
def _catalog(lang: str) -> dict:
    if lang == FALLBACK:
        return {}
    path = resources.files("xsptune").joinpath("locales", f"{lang}.json")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _(text: str) -> str:
    """Translate ``text`` (an English source string). Use ``.format()`` for variables."""
    return _catalog(language()).get(text) or text
