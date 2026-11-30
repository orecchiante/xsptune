#!/bin/bash
# XSPtune.app launcher: opens XSPtune if it is installed; otherwise runs the installer in Terminal.
# The .app holds only this script, the installer and the icon: Python and Qt are installed separately.
app="$(cd "$(dirname "$0")/../.." && pwd)"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

bin=""
if command -v uv >/dev/null 2>&1; then
  bin="$(uv tool dir --bin 2>/dev/null)/xsptune-gui"
fi
[ -x "$bin" ] || bin="$HOME/.local/bin/xsptune-gui"
if [ -x "$bin" ]; then
  export XSPTUNE_APP="$app"          # lets Help > Uninstall XSPtune move this .app to the Trash
  exec "$bin" "$@"
fi

# Not installed: a small .command in a private temporary folder runs the bundled installer in Terminal.
tmp="$(mktemp -d "${TMPDIR:-/tmp}/xsptune-setup.XXXXXX")" || exit 1
setup="$tmp/XSPtune setup.command"
printf '#!/bin/bash\nexec /bin/bash %q --then-open %q\n' "$app/Contents/Resources/install.sh" "$app" > "$setup"
chmod 700 "$setup"
exec /usr/bin/open -a Terminal "$setup"
