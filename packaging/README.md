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
.venv/bin/python tools/build_launchers.py --repo OWNER/NAME      # writes dist/
```

It writes the wheel, `XSPtune-X.Y.Z-macOS.zip`, `-Linux.tar.gz`, `-Windows.zip` and `SHA256SUMS`. Attach all
of them to the GitHub release `vX.Y.Z`: the launchers install `xsptune[gui]` from that release's wheel. They
bundle no Python, Qt or libusb; on first start `install.sh` (macOS, Linux) or `XSPtune.cmd` (Windows) installs
uv with Astral's official installer if needed and then runs `uv tool install --python 3.13`, showing every step.

To try a launcher before the release exists, point it at a local wheel:
`--source "xsptune[gui] @ file:///path/to/xsptune-X.Y.Z-py3-none-any.whl"`.
