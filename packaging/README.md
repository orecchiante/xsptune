# Packaging assets

* `xsptune.icns` (macOS) and `xsptune.ico` (Windows): application icon, generated from the SVG sources in
  `src/xsptune/gui/resources/`, which are the files to edit:
  * `xsptune.svg`: the icon (64 px and up);
  * `xsptune-small.svg`: a simplified drawing for 16–48 px, where the full one's details turn into noise.

  Regenerate the icons (also `src/xsptune/gui/resources/xsptune.png`) with:

```sh
.venv/bin/python tools/make_icons.py
```

  It needs only PySide6 (QtSvg); the `.icns` is built with macOS's `iconutil`. QtSvg ignores SVG filters
  and clip paths, so the sources draw shadows and the strap with plain shapes.

The icon is an original drawing of a generic portable speaker with a gear; it carries no brand marks.

## Launchers and releases

`launchers/` holds the templates of XSPtune's launchers; `tools/build_launchers.py` fills them in:

```sh
.venv/bin/python tools/build_launchers.py      # writes dist/
```

It writes the wheel, `XSPtune-X.Y.Z-macOS.zip`, `-Linux.tar.gz`, `-Windows.zip` and `SHA256SUMS`. Each
launcher carries XSPtune's own wheel and its SHA-256, so it works without the release page; they bundle no
Python, Qt or libusb. On first start `install.sh` (macOS, Linux) or `XSPtune.cmd` (Windows) installs uv with
Astral's official installer if needed, checks the wheel's SHA-256 and runs `uv tool install --python 3.15`,
which downloads Python and Qt from their official sources, showing every step. Dependencies are capped at their
current major versions (`PySide6-Essentials<7`, `pyserial<4`) so that a future incompatible release cannot
break new installs of a version that is no longer updated.

On Windows the zip carries two launchers that do the same: `XSPtune.cmd`, a plain script, and `XSPtune.exe`
(`launchers/windows-launcher.c`), which has XSPtune's icon and opens no console window once XSPtune is
installed. The `.exe` is built on Windows with MinGW-w64 by `launchers/build-windows-exe.sh` and added with
`--windows-exe XSPtune.exe`; it downloads nothing itself and runs `XSPtune.cmd` when XSPtune is not installed.

**Releases are built by GitHub Actions** (`.github/workflows/release.yml`): pushing a tag `vX.Y.Z` that matches
`__version__` builds `XSPtune.exe` on Windows, then the wheel, the source package, the launchers and
`SHA256SUMS` on Linux, checks them with `check_public_files.py` and publishes the release with the notes of that
version in `CHANGELOG.md`.

For tests, `XSPTUNE_SOURCE` makes a launcher install another requirement instead of its own wheel.
