#!/bin/bash
# Build XSPtune.exe (packaging/launchers/windows-launcher.c) with MinGW-w64, on Windows (Git Bash, as on the
# GitHub Actions windows runners). Usage: build-windows-exe.sh OUTPUT.exe
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"     # absolute: the build runs in this folder
[ -d /c/mingw64/bin ] && export PATH="/c/mingw64/bin:$PATH"
version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$here/../../src/xsptune/__init__.py")"
case "$version" in [0-9]*.[0-9]*.[0-9]*) ;; *) echo "unexpected version: $version" >&2; exit 1 ;; esac
numbers="$(echo "$version" | sed 's/[^0-9.].*//; s/\./,/g'),0"
tmp="$(mktemp -d)"
cd "$here"
windres "-DXSPTUNE_VERSION_STR=\\\"$version\\\"" "-DXSPTUNE_VERSION_NUM=$numbers" \
  windows-launcher.rc -O coff -o "$tmp/launcher-res.o"
gcc -O2 -Wall -Wextra -municode -mwindows -o "$out" windows-launcher.c "$tmp/launcher-res.o" -lshlwapi -lshell32
rm -rf "$tmp"
echo "built $out ($version)"
