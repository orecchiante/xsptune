"""Uninstall XSPtune when it was installed by its launcher (``uv tool install``).

The GUI (Help ▸ Uninstall XSPtune…) quits and opens a visible terminal that runs :func:`script`: it waits for
the app to close, runs ``uv tool uninstall xsptune``, removes what the launcher added (Linux menu entry and
icon, Windows Start-menu shortcut and icon) and moves ``XSPtune.app`` to the Trash on macOS. It then asks,
defaulting to no, whether to delete the backups and settings too. uv itself stays: other programs may use it.
"""
from __future__ import annotations

import os
import shlex
import shutil
import sys
from pathlib import Path

from .i18n import _
from .workspace import home

APP_ENV = "XSPTUNE_APP"            # set by the macOS launcher to the .app it was started from


def installed_by_launcher() -> bool:
    """True when this copy lives in uv's tool folder (``…/uv/tools/xsptune``), as the launcher installs it."""
    prefix = Path(sys.prefix)
    return prefix.name == "xsptune" and prefix.parent.name == "tools"


def uv() -> str | None:
    name = "uv.exe" if sys.platform == "win32" else "uv"
    local = Path.home() / ".local" / "bin" / name
    return shutil.which("uv") or (str(local) if local.exists() else None)


def mac_app() -> Path | None:
    """The XSPtune.app that started this copy, if it really is XSPtune's launcher bundle."""
    value = os.environ.get(APP_ENV, "")
    app = Path(value) if value else None
    if app and app.is_absolute() and app.suffix == ".app" and (app / "Contents" / "MacOS" / "XSPtune").is_file():
        return app
    return None


def linux_entries() -> list[Path]:
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return [data / "applications" / "xsptune.desktop", data / "icons" / "hicolor" / "256x256" / "apps" / "xsptune.png"]


def data_folder() -> Path | None:
    """XSPtune's data folder, offered for deletion only if it clearly is one (never home or the root)."""
    path = home()
    try:
        path = path.resolve()
    except OSError:
        return None
    if not path.is_dir() or path in (Path(path.anchor), Path.home().resolve()):
        return None
    return path if path.name == ".xsptune" or (path / ".lock").exists() else None


def script(pid: int) -> str:
    """The uninstall script for this system (bash, or a .cmd batch file on Windows)."""
    uv_cmd = uv() or "uv"
    data = data_folder()
    texts = {
        "title": _("Uninstall XSPtune"),
        "what": _("This removes XSPtune and the shortcuts its launcher added. uv stays installed, because other "
                  "programs may use it."),
        "go": _("Press Enter to uninstall, or close this window to cancel."),
        "fail": _("XSPtune could not be uninstalled. Nothing else was changed."),
        "ask": _("Also delete your backups and settings in {path}? They contain your Bluetooth pairings and "
                 "cannot be recovered. Type y and press Enter to delete them; press Enter alone to keep them.")
               .format(path=data) if data else "",
        "kept": _("Your backups and settings were kept."),
        "done": _("XSPtune was uninstalled. You can close this window."),
    }
    if sys.platform == "win32":
        return _windows(pid, uv_cmd, data, texts)
    return _posix(pid, uv_cmd, data, texts)


def _posix(pid: int, uv_cmd: str, data: Path | None, t: dict) -> str:
    q = shlex.quote
    lines = ["#!/bin/bash", "clear",
             f"printf '\\n  %s\\n\\n  %s\\n\\n  %s ' {q(t['title'])} {q(t['what'])} {q(t['go'])}",
             "read -r _",
             f"while kill -0 {int(pid)} 2>/dev/null; do sleep 0.5; done",       # wait for XSPtune to quit
             f"printf '\\n  → uv tool uninstall xsptune\\n\\n'",
             f"{q(uv_cmd)} tool uninstall xsptune || {{ printf '\\n  %s\\n' {q(t['fail'])}; read -r _; exit 1; }}"]
    if sys.platform == "darwin":
        app = mac_app()
        if app:
            lines += [f"app={q(str(app))}",
                      'if [ -d "$app" ]; then dest="$HOME/.Trash/XSPtune.app"; '
                      '[ -e "$dest" ] && dest="$HOME/.Trash/XSPtune $(date +%Y%m%d-%H%M%S).app"; '
                      'mv "$app" "$dest" && printf "\\n  → %s\\n" "$dest"; fi']
    else:
        lines += [f"rm -f -- {q(str(p))}" for p in linux_entries()]
    if data:
        lines += [f"printf '\\n  %s ' {q(t['ask'])}", "read -r answer",
                  f'case "$answer" in y|Y) rm -rf -- {q(str(data))} && printf "\\n  → %s\\n" {q(str(data))} ;; '
                  f"*) printf '\\n  %s\\n' {q(t['kept'])} ;; esac"]
    lines += [f"printf '\\n  %s\\n\\n' {q(t['done'])}", "read -r _", ""]
    return "\n".join(lines)


def _windows(pid: int, uv_cmd: str, data: Path | None, t: dict) -> str:
    def echo(text: str) -> str:
        return "echo   " + text.replace("^", "^^").replace("&", "^&").replace("<", "^<").replace(">", "^>").replace("|", "^|")
    lines = ["@echo off", "chcp 65001 >nul", "echo.", echo(t["title"]), "echo.", echo(t["what"]), "echo.",
             echo(t["go"]), "pause >nul",
             ":wait",                                                           # wait for XSPtune to quit
             f'tasklist /FI "PID eq {int(pid)}" 2>nul | find "{int(pid)}" >nul && (timeout /t 1 /nobreak >nul & goto wait)',
             "echo.", "echo   ^> uv tool uninstall xsptune",
             f'"{uv_cmd}" tool uninstall xsptune || goto fail',
             'del /q "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\XSPtune.lnk" 2>nul',
             'if exist "%LOCALAPPDATA%\\XSPtune" rmdir /s /q "%LOCALAPPDATA%\\XSPtune"']
    if data:
        lines += ["echo.", echo(t["ask"]), 'set "answer="', "set /p answer=",
                  f'if /i "%answer%"=="y" (rmdir /s /q "{data}") else ({echo(t["kept"])})']
    lines += ["echo.", echo(t["done"]), "pause >nul", "exit /b 0",
              ":fail", "echo.", echo(t["fail"]), "pause >nul", "exit /b 1", ""]
    return "\r\n".join(lines)
