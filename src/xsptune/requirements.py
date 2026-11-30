"""What XSPtune needs from the system, and how to install what is missing.

XSPtune does not bundle third-party programs: libusb, Apple's command line tools, the WinUSB driver and
ffmpeg/lame are installed separately, from their official sources, so they stay up to date. This module
checks them and offers the official install command (run in a visible terminal, see :func:`run_in_terminal`)
or the official web page. Used by the GUI's Requirements window; ``xsptune doctor`` covers the same ground.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .i18n import _

BREW_PATHS = ("/opt/homebrew/bin/brew", "/usr/local/bin/brew")
BREW_INSTALL = '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
OPEN = "/usr/bin/open"                                     # replaced in tests


@dataclass
class Requirement:
    key: str
    label: str
    ok: bool | None                     # None: cannot be checked automatically
    required: bool                      # False: only for an optional feature
    detail: str = ""
    command: str | None = None          # official install command, run in a visible terminal
    url: str | None = None              # official page


def _which(name: str) -> str | None:
    """``shutil.which`` plus the usual install folders, missing from PATH when started from a launcher."""
    extra = ["/opt/homebrew/bin", "/usr/local/bin"] if sys.platform == "darwin" else []
    path = os.pathsep.join([os.environ.get("PATH", ""), *extra])
    return shutil.which(name, path=path)


def brew() -> str | None:
    return next((p for p in BREW_PATHS if os.access(p, os.X_OK)), None)


def _linux_install(packages: dict[str, str]) -> str | None:
    """``sudo <manager> install …`` for the first package manager found (apt, dnf, pacman, zypper)."""
    for manager, template in (("apt-get", "sudo apt-get install -y {}"), ("dnf", "sudo dnf install -y {}"),
                              ("pacman", "sudo pacman -S --needed {}"), ("zypper", "sudo zypper install {}")):
        if manager in packages and shutil.which(manager):
            return template.format(packages[manager])
    return None


def _libusb_ok() -> bool:
    from .transport.uboot import LoaderError, _load_libusb
    try:
        _load_libusb(None)
        return True
    except (LoaderError, OSError):
        return False


def check() -> list[Requirement]:
    """The current state of every requirement for this system, required ones first."""
    from . import privileged
    reqs: list[Requirement] = []
    darwin, windows = sys.platform == "darwin", sys.platform == "win32"
    libusb_ok = _libusb_ok()

    if darwin:
        has_brew = brew() is not None
        if not libusb_ok and not has_brew:
            reqs.append(Requirement(
                "homebrew", _("Homebrew (to install libusb)"), False, True,
                _("Homebrew is the usual way to install libusb on a Mac. Install it first, then libusb."),
                BREW_INSTALL, "https://brew.sh"))
        reqs.append(Requirement(
            "libusb", _("libusb (USB access for backup and write)"), libusb_ok, True,
            _("Small open-source library XSPtune uses to talk to the speaker over USB."),
            f"{brew()} install libusb" if has_brew else None, "https://libusb.info"))
        try:
            privileged.find_python()
            tools_ok = True
        except privileged.HelperUnavailable:
            tools_ok = False
        reqs.append(Requirement(
            "clt", _("Apple's command line tools"), tools_ok, True,
            _("Provide the system-protected Python that runs XSPtune's small USB helper. Apple installs them "
              "for free; a window from macOS guides you."),
            "xcode-select --install", "https://developer.apple.com/xcode/resources/"))
    elif windows:
        reqs.append(Requirement(
            "libusb", _("libusb (USB access for backup and write)"), libusb_ok, True,
            _("Download the latest release and put libusb-1.0.dll (from its VS2022\\MS64\\dll folder) next to "
              "XSPtune's python.exe or in a folder on PATH."),
            None, "https://github.com/libusb/libusb/releases"))
        reqs.append(Requirement(
            "winusb", _("WinUSB driver for the speaker in maintenance mode"), None, True,
            _("With the speaker in maintenance mode (USB ID 4c4a:3442), use Zadig to install the WinUSB driver. "
              "Experimental."),
            None, "https://zadig.akeo.ie"))
    else:
        reqs.append(Requirement(
            "libusb", _("libusb (USB access for backup and write)"), libusb_ok, True,
            _("Small open-source library XSPtune uses to talk to the speaker over USB."),
            _linux_install({"apt-get": "libusb-1.0-0", "dnf": "libusb1", "pacman": "libusb",
                            "zypper": "libusb-1_0-0"}), "https://libusb.info"))
        rule = os.path.exists("/etc/udev/rules.d/60-xsptune.rules")
        pkexec = shutil.which("pkexec") is not None
        reqs.append(Requirement(
            "usb_permission", _("Permission to use the speaker over USB"), rule or pkexec, True,
            _("XSPtune asks for your password with polkit (pkexec), or you can install the udev rule described "
              "in docs/platforms.md."),
            _linux_install({"apt-get": "pkexec", "dnf": "polkit", "pacman": "polkit", "zypper": "polkit"}),
            "https://www.freedesktop.org/wiki/Software/polkit/"))

    tools_missing = [t for t in ("ffmpeg", "lame") if not _which(t)]
    if darwin:
        command = f"{brew()} install ffmpeg lame" if brew() else None
    elif windows:
        command = None
    else:
        command = _linux_install({"apt-get": "ffmpeg lame", "dnf": "ffmpeg lame", "pacman": "ffmpeg lame",
                                  "zypper": "ffmpeg lame"})
    reqs.append(Requirement(
        "audio_tools", _("ffmpeg and lame (only to create your own sound sets)"), not tools_missing, False,
        _("Convert and encode audio for custom tone sets. Not needed for anything else."),
        command, "https://ffmpeg.org/download.html"))
    return reqs


def missing_required(reqs: list[Requirement] | None = None) -> list[Requirement]:
    return [r for r in (check() if reqs is None else reqs) if r.required and r.ok is False]


def terminal_script(command: str, title: str, done: str) -> str:
    """A bash script that shows ``command``, runs it and waits for Enter so the result can be read."""
    q = shlex.quote
    return "\n".join([
        "#!/bin/bash", "clear",
        f"printf '\\n  %s\\n\\n  $ %s\\n\\n' {q(title)} {q(command)}",
        command,
        "code=$?",
        f"printf '\\n  %s\\n' {q(done)}",
        "read -r _", ""])


def _linux_terminal(script: Path) -> list[str] | None:
    for name, args in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                       ("xfce4-terminal", ["-x"]), ("kitty", []), ("alacritty", ["-e"]), ("xterm", ["-e"])):
        path = shutil.which(name)
        if path:
            return [path, *args, "/bin/bash", str(script)]
    return None


def open_terminal(script: str, name: str = "install") -> bool:
    """Open a visible terminal window that runs ``script`` (bash on macOS and Linux, a .cmd batch file on
    Windows), written to a private temporary folder. Returns False if no terminal could be opened."""
    folder = Path(tempfile.mkdtemp(prefix=f"xsptune-{name}-"))
    if sys.platform == "win32":
        path = folder / f"{name}.cmd"
        path.write_text(script.replace("\r\n", "\n").replace("\n", "\r\n"), encoding="utf-8")
        argv = ["cmd", "/c", "start", "XSPtune", "cmd", "/c", str(path)]
    else:
        path = folder / (f"{name}.command" if sys.platform == "darwin" else f"{name}.sh")
        path.write_text(script, encoding="utf-8")
        path.chmod(0o700)
        argv = [OPEN, "-a", "Terminal", str(path)] if sys.platform == "darwin" else _linux_terminal(path)
    if not argv:
        return False
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, start_new_session=sys.platform != "win32")
        return True
    except OSError:
        return False


def run_in_terminal(command: str) -> bool:
    """Open a visible terminal window that runs ``command``; returns False if no terminal could be opened.
    ``command`` is always one of this module's fixed install commands, never text from elsewhere."""
    title = _("XSPtune runs this official install command:")
    done = _("Finished. Press Enter to close this window, then choose “Check again” in XSPtune.")
    if sys.platform == "win32":
        return open_terminal(f"@echo off\necho {title}\necho.\n{command}\necho.\necho {done}\npause >nul\n")
    return open_terminal(terminal_script(command, title, done))
