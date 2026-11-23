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
