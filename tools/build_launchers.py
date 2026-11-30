#!/usr/bin/env python3
"""Build XSPtune's release files: the wheel and the three small launchers.

    python tools/build_launchers.py --repo OWNER/NAME [--out dist]

Writes to ``dist/``:

* ``xsptune-X.Y.Z-py3-none-any.whl``: XSPtune itself, to attach to the GitHub release ``vX.Y.Z``;
* ``XSPtune-X.Y.Z-macOS.zip`` (``XSPtune.app``), ``XSPtune-X.Y.Z-Linux.tar.gz`` and
  ``XSPtune-X.Y.Z-Windows.zip`` (``XSPtune.cmd``, plus ``XSPtune.exe`` with ``--windows-exe``): launchers of a few KB that, on first start, install Python, Qt and XSPtune
  from official sources with uv (see ``packaging/launchers/``). Nothing third-party is bundled;
* ``SHA256SUMS``.

The launchers install ``xsptune[gui]`` from the wheel attached to that release, so the release must carry
the wheel. Needs only the Python standard library and pip.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAUNCHERS = ROOT / "packaging" / "launchers"
INFO_PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>XSPtune</string>
  <key>CFBundleDisplayName</key><string>XSPtune</string>
  <key>CFBundleIdentifier</key><string>io.github.xsptune</string>
  <key>CFBundleVersion</key><string>{version}</string>
  <key>CFBundleShortVersionString</key><string>{version}</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>XSPtune</string>
  <key>CFBundleIconFile</key><string>xsptune</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
"""


def version() -> str:
    text = (ROOT / "src" / "xsptune" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1)


def source(repo: str, ver: str) -> str:
    wheel = f"xsptune-{ver}-py3-none-any.whl"
    return f"xsptune[gui] @ https://github.com/{repo}/releases/download/v{ver}/{wheel}"


def fill(name: str, ver: str, src: str, crlf: bool = False) -> bytes:
    text = (LAUNCHERS / name).read_text(encoding="utf-8").replace("@SOURCE@", src).replace("@VERSION@", ver)
    if "@" + "SOURCE@" in text or "@" + "VERSION@" in text:
        raise SystemExit(f"unfilled placeholder in {name}")
    if crlf:
        text = text.replace("\r\n", "\n").replace("\n", "\r\n")
    return text.encode("utf-8")


def _zip(path: Path, entries: list[tuple[str, bytes, int]]) -> None:
    """A zip that keeps Unix permissions (the .app's scripts must stay executable)."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o100000 | mode) << 16
            info.create_system = 3
            z.writestr(info, data, zipfile.ZIP_DEFLATED)


def build(repo: str, out: Path, src: str | None = None, windows_exe: Path | None = None) -> list[Path]:
    ver = version()
    src = src or source(repo, ver)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q",
                        "-w", tmp, str(ROOT)], check=True)
        wheels = list(Path(tmp).glob(f"xsptune-{ver}-*.whl"))
        if len(wheels) != 1:
            raise SystemExit("the wheel was not built")
        wheel = out / wheels[0].name
        wheel.write_bytes(wheels[0].read_bytes())

    icns = (ROOT / "packaging" / "xsptune.icns").read_bytes()
    png = (ROOT / "src" / "xsptune" / "gui" / "resources" / "xsptune.png").read_bytes()
    ico = (ROOT / "packaging" / "xsptune.ico").read_bytes()
    install = fill("install.sh", ver, src)

    mac = out / f"XSPtune-{ver}-macOS.zip"
    _zip(mac, [("XSPtune.app/Contents/Info.plist", INFO_PLIST.format(version=ver).encode(), 0o644),
               ("XSPtune.app/Contents/MacOS/XSPtune", fill("macos-launcher.sh", ver, src), 0o755),
               ("XSPtune.app/Contents/Resources/install.sh", install, 0o755),
               ("XSPtune.app/Contents/Resources/xsptune.icns", icns, 0o644)])

    linux = out / f"XSPtune-{ver}-Linux.tar.gz"
    with tarfile.open(linux, "w:gz") as t:
        for name, data, mode in (("xsptune/xsptune-launcher.sh", fill("linux-launcher.sh", ver, src), 0o755),
                                 ("xsptune/install.sh", install, 0o755),
                                 ("xsptune/xsptune.png", png, 0o644)):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), mode, 1767225600
            t.addfile(info, io.BytesIO(data))

    windows = out / f"XSPtune-{ver}-Windows.zip"
    entries = [("XSPtune/XSPtune.cmd", fill("XSPtune.cmd", ver, src, crlf=True), 0o644),
               ("XSPtune/xsptune.ico", ico, 0o644)]
    if windows_exe:                      # built on Windows from packaging/launchers/windows-launcher.c
        data = Path(windows_exe).read_bytes()
        if data[:2] != b"MZ":
            raise SystemExit(f"{windows_exe} is not a Windows program")
        entries.insert(0, ("XSPtune/XSPtune.exe", data, 0o755))
    _zip(windows, entries)

    files = [wheel, mac, linux, windows]
    sums = out / "SHA256SUMS"
    sums.write_text("".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files))
    return [*files, sums]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", required=True, help="GitHub repository that will hold the release, OWNER/NAME")
    p.add_argument("--out", type=Path, default=ROOT / "dist")
    p.add_argument("--windows-exe", type=Path,
                   help="XSPtune.exe built from packaging/launchers/windows-launcher.c, added to the Windows zip")
    p.add_argument("--source", help="install from this requirement instead (tests before a release), e.g. "
                                    "'xsptune[gui] @ file:///path/to/xsptune-X.Y.Z-py3-none-any.whl'")
    args = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        p.error("--repo must look like OWNER/NAME")
    for f in build(args.repo, args.out, args.source, args.windows_exe):
        print(f"{f.stat().st_size:>9}  {f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
