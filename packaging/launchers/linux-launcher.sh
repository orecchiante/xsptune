#!/bin/bash
# XSPtune launcher for Linux: opens XSPtune if it is installed; otherwise installs it (in a terminal,
# showing every step) and adds it to the applications menu. Python and Qt are installed separately.
here="$(cd "$(dirname "$0")" && pwd)"
export PATH="$HOME/.local/bin:$PATH"

bin=""
if command -v uv >/dev/null 2>&1; then
  bin="$(uv tool dir --bin 2>/dev/null)/xsptune-gui"
fi
[ -x "$bin" ] || bin="$HOME/.local/bin/xsptune-gui"
if [ -x "$bin" ]; then
  exec "$bin" "$@"
fi

if [ ! -t 0 ]; then
  # Started from a file manager: reopen this script in a terminal window so the installation is visible.
  for t in x-terminal-emulator gnome-terminal konsole xfce4-terminal kitty alacritty xterm; do
    if command -v "$t" >/dev/null 2>&1; then
      case "$t" in
        gnome-terminal) exec "$t" -- /bin/bash "$0" ;;
        xfce4-terminal) exec "$t" -x /bin/bash "$0" ;;
        kitty) exec "$t" /bin/bash "$0" ;;
        *) exec "$t" -e /bin/bash "$0" ;;
      esac
    fi
  done
  echo "Open a terminal and run: bash \"$0\"" >&2
  exit 1
fi
exec /bin/bash "$here/install.sh" --desktop "$here/xsptune.png"
