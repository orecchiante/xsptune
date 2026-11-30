#!/bin/bash
# XSPtune first-start installer (macOS and Linux), run in a visible terminal by the launcher.
#
# The launcher carries XSPtune's own package (@WHEEL@) and its SHA-256, but no Python or Qt:
#   1. uv, the Python package manager (official installer from astral.sh), if it is missing;
#   2. `uv tool install` of that package, after checking its SHA-256: uv downloads Python, Qt (PySide6) and
#      pyserial from their official sources, into the user's folder.
# Nothing runs as administrator. Uninstall with: uv tool uninstall xsptune
#
# Usage: install.sh --then-open APP        (macOS: reopen the .app when done)
#        install.sh --desktop ICON         (Linux: add a menu entry with ICON, then start XSPtune)
set -u
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHEEL="$here/@WHEEL@"
WHEEL_SHA256="@WHEEL_SHA256@"
SOURCE="${XSPTUNE_SOURCE:-$WHEEL[gui]}"      # XSPTUNE_SOURCE: another requirement, for tests
PYTHON_VERSION="3.15"
UV_INSTALLER="https://astral.sh/uv/install.sh"
export PATH="$HOME/.local/bin:$PATH"
mode="${1:-}"
target="${2:-}"

fail() {
  printf '\n  ✗ %s\n\n  Nothing else was changed. Press Enter to close this window.\n' "$1"
  read -r _
  exit 1
}

clear
cat <<EOF

  XSPtune @VERSION@ — first start

  XSPtune is not installed yet. This window installs it from official sources:

    1. uv, the Python installer from astral.sh (only if it is missing);
    2. XSPtune, which comes with this download, with Python $PYTHON_VERSION and Qt, downloaded by uv
       (about 200 MB, only this once).

  Everything goes into your user folder. No administrator password is needed.

  Press Enter to continue, or close this window to cancel.
EOF
read -r _

if ! command -v uv >/dev/null 2>&1; then
  printf '\n  → Installing uv:  curl -LsSf %s | sh\n\n' "$UV_INSTALLER"
  command -v curl >/dev/null 2>&1 || fail "curl is needed to download uv. Install curl and try again."
  curl -LsSf "$UV_INSTALLER" | env UV_NO_MODIFY_PATH=1 sh || fail "uv could not be installed."
  command -v uv >/dev/null 2>&1 || fail "uv was installed but cannot be found in ~/.local/bin."
fi

if [ -z "${XSPTUNE_SOURCE:-}" ]; then
  [ -f "$WHEEL" ] || fail "XSPtune's package is missing from this download. Download the launcher again."
  got="$( (shasum -a 256 "$WHEEL" 2>/dev/null || sha256sum "$WHEEL") | cut -d' ' -f1)"
  [ "$got" = "$WHEEL_SHA256" ] || fail "XSPtune's package in this download is damaged or was changed. Download the launcher again."
fi

printf '\n  → uv tool install --python %s "%s"\n\n' "$PYTHON_VERSION" "$SOURCE"
uv tool install --force --python "$PYTHON_VERSION" "$SOURCE" || fail "XSPtune could not be installed."
bin="$(uv tool dir --bin 2>/dev/null)"
[ -x "$bin/xsptune-gui" ] || bin="$HOME/.local/bin"
[ -x "$bin/xsptune-gui" ] || fail "xsptune-gui was not found after the installation."

if [ "$mode" = "--desktop" ]; then
  apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  icons="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
  mkdir -p "$apps" "$icons"
  [ -f "$target" ] && cp "$target" "$icons/xsptune.png"
  cat > "$apps/xsptune.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=XSPtune
Comment=Customize the Xiaomi Sound Pocket speaker
Exec=$bin/xsptune-gui
Icon=xsptune
Terminal=false
Categories=AudioVideo;Audio;Utility;
EOF
  printf '\n  ✓ XSPtune is installed and is now in your applications menu.\n'
  (setsid "$bin/xsptune-gui" >/dev/null 2>&1 </dev/null &) 2>/dev/null || ("$bin/xsptune-gui" >/dev/null 2>&1 &)
  printf '\n  You can close this window.\n'
  read -r -t 10 _ || true
  exit 0
fi

printf '\n  ✓ XSPtune is installed. Opening it…\n'
if [ "$mode" = "--then-open" ] && [ -n "$target" ]; then
  /usr/bin/open "$target"
fi
own_tty=$(tty 2>/dev/null) || own_tty=
for n in 5 4 3 2 1; do printf '\r  This window closes in %s s… ' "$n"; sleep 1; done
printf '\n'
case "$own_tty" in
  /dev/*) nohup /usr/bin/osascript -e 'on run argv' -e 'delay 0.5' -e 'tell application "Terminal"' \
      -e 'repeat with w in windows' -e 'try' -e 'if tty of tab 1 of w is (item 1 of argv) then' \
      -e 'close w' -e 'exit repeat' -e 'end if' -e 'end try' -e 'end repeat' -e 'end tell' -e 'end run' \
      "$own_tty" >/dev/null 2>&1 </dev/null & ;;
esac
exit 0
