# AGENTS.md — guide for coding agents and contributors

This file is the fastest way to become productive in this repository. Read it fully before editing.

## What this project is

XSPtune (command `xsptune`) is a Python CLI that backs up and edits the SPI flash of the Xiaomi
Sound Pocket, a JieLi JL701N (BR28) speaker. The project is focused on that device; other BR28
devices are a possible bonus, never a reason to loosen a safety check. Reference hardware: Xiaomi Sound Pocket MDZ-37-DB, firmware `JL701N_V1.4.2-@20231030`, flash ID
`0x856014` (1 MiB). Everything in `docs/` was verified on that unit unless marked otherwise.

## Repository map

| Path | Responsibility |
|---|---|
| `src/xsptune/crypto.py` | CRC16-CCITT, ENC stream cipher, address-keyed `sfc_crypt`, chip-key descrambler |
| `src/xsptune/jlfs.py` | 32-byte JLFS file entries: parse, CRC update, lists |
| `src/xsptune/image.py` | `FlashImage`: raw ↔ logical (decrypted) views, layout discovery, editable sectors |
| `src/xsptune/tones.py` | Prompt tones: list, MP3 `global_gain` attenuation, sound recognition (`same_sound`, `identify`) and sound sets |
| `src/xsptune/tonesets/` | Tone sets: XSPtune's own (`soft`, `classic`, `crystal`, `minimal`, MP3s built by `tools/tone_sets.py build`) and imported ones (`~/.xsptune/sets`, keys `user-…`); `validate`/`install`/`remove`; the visible sets folder `inbox_dir()` (`~/Documents/XSPtune/Sets`, `XSPTUNE_SETS`) and `pending_imports()`; `guide.md` + `example-arcade.json` (`xsptune sets guide`) |
| `src/xsptune/setmaker.py` | Make sets: synthesis (voices, recipes), LAME encoding, speaker loudness calibration, previews; `design`/`convert` (`xsptune sets design|convert`, need lame + ffmpeg) |
| `src/xsptune/cfgtool.py` | `cfg_tool.bin` items (Bluetooth name, …) |
| `src/xsptune/effects.py` | `eq_cfg_hw.bin` records (EQ modules) |
| `src/xsptune/transport/serial_cfg.py` | Normal mode: read-only cfg-tool protocol over USB CDC, enter maintenance |
| `src/xsptune/transport/uboot.py` | Maintenance mode: BR28 USB loader over libusb (ctypes), `CommandFilter` |
| `src/xsptune/loaderblob.py` | Downloads and SHA-256-checks JieLi's `br28loader.bin` (never vendored) |
| `src/xsptune/usbhelper.py` | **The only code that runs as root**: USB helper (stdlib only, Python 3.9 syntax), install checks, message format, socket server |
| `src/xsptune/privileged.py` | Unprivileged side of the helper: protected Python, staging/install script, `HelperLink` (cancel vs connect), `RemotePort`, CLI launch |
| `src/xsptune/requirements.py` | What the system must provide (libusb, Command Line Tools, polkit, WinUSB, ffmpeg/lame), official install commands run in a visible terminal; GUI: `gui/requirements.py` (Help ▸ Requirements, also at start-up when something required is missing) |
| `src/xsptune/workspace.py` | Per-device directory: `original.bin`, `current.bin`, `pending.bin`, backups |
| `src/xsptune/operations.py` | **Backup, plan, apply, adopt-original**: the only code that writes the flash; shared by CLI and GUI |
| `src/xsptune/i18n.py`, `locales/*.json` | Translations: `_("English text")`, catalogs keyed by the English source; language = `--lang` > `XSPTUNE_LANG` > saved (`settings.json`) > system |
| `src/xsptune/edits.py` | Offline edits (tones, name, EQ, reset) and `state()`: shared by CLI and GUI |
| `src/xsptune/eqcurve.py` | EQ frequency response (RBJ biquads) for drawing |
| `src/xsptune/gui/` | Qt GUI (optional extra `gui`): `app.py` window, `pages.py`, `operation.py` (backup/write view), `aiset.py` (“Create with AI…” instructions), `eqwidget.py` (curve, `BandSlider`), `runner.py` (`DeviceRun`: operation in a worker thread, helper via Terminal+sudo/pkexec), `tasks.py` (background queue), `player.py` |
| `src/xsptune/cli/` | Command line: `common.py` (`open_port`: loader or USB helper, mode switching, error texts), `device.py`, `edit.py`, `guide.py` |
| `tests/` | `test_core.py`, `test_operations.py` (fault-injecting fake loader), `test_cli.py`, `test_i18n.py`, `test_eqcurve.py`, `test_gui.py` (offscreen, skipped without PySide6; `gui_demo.py` builds a synthetic workspace and can open the GUI on it); `test_local_regression.py` (real backups, opt-in) |
| `tools/i18n_extract.py` | Extract/check/update translatable strings |
| `tools/tone_sets.py` | `build`: XSPtune's own sets (recipes in `SETS`, synthesis from `xsptune.setmaker`) |
| `tools/build_launchers.py`, `packaging/launchers/` | Release files: the wheel and the few-KB launchers (macOS `.app`, Linux script, Windows `.cmd`) that install Python, Qt and XSPtune with uv from official sources on first start. Nothing third-party is bundled |
| `tools/make_icons.py` | Render `xsptune.png`, `.icns` and `.ico` from the SVG sources (QtSvg + `iconutil`) |

## Invariants — do not break these

1. **Never vendor or commit firmware.** No flash images, factory tone files, `br28loader.bin` or device
   workspaces. Tests build synthetic images (`tests/fixtures.py`). The only audio in the repository is
   `src/xsptune/tonesets/`, synthesised from scratch by `tools/tone_sets.py` (never sampled from a device).
2. **Never hard-code the chip key.** It may differ between units. It comes from the loader (`READ_KEY`)
   and is stored per device. The image parser rejects a wrong key.
3. **All flash writes go through `operations.apply`** and follow: read twice → compare with `current.bin`
   → erase → *verify 0xFF* → write → read twice and compare. Never verify through the serial port:
   after a write the firmware returns stale (cached) data until reboot.
4. **Only sectors in `Layout.editable_sectors()` may be written** (tone directory, `cfg_tool.bin`,
   `eq_cfg_hw.bin`). `CommandFilter` additionally refuses chip/block erase, flash-command changes and
   chip-key writes, and allows sector writes only for the approved plan.
5. **Edits are relative to `original.bin`** (first backup, or a file accepted by `adopt-original`, which must match the device outside editable/VM sectors). Tone levels are recomputed from the original each time, so
   commands are idempotent and never accumulate.
6. **Files keep their size.** Changing a file's size would move the following JLFS entries; not supported.
7. Header/boot area (`< 0x2000`), `app.bin`, `VM`, `BTIF`, `USER` and `p11_code.bin` are read-only.
8. **Only `usbhelper.py` runs as root**, and it stays standard-library only, Python 3.9-compatible, free of
   file access and of any search path an unprivileged user controls (no `PYTHONPATH`, no home folders, no
   configurable libusb). Never relaunch the CLI or GUI with `sudo`, never pass the workspace to root.
9. Backups are accepted only after full verification; writes check the whole plan before the first erase and
   hold the workspace lock (`workspace.lock`).

## Facts that are easy to get wrong

* The serial `READ_ADDR_RANGE` window below `0x100000` returns a transformed view and depends on how
  requests are split; above `0x100000` it returns raw bytes (the 1 MiB chip wraps). Requests must not
  cross 4 KiB boundaries. Prefer the loader for anything that matters.
* `cfg_tool.bin` items 524 (`tone_vol`, volumes), 603 (auto-off) and 537 are **compiled out** of this
  firmware: editing them has no effect (verified). The Bluetooth name (101) works.
* JLFS data CRCs cover `size - 32` bytes for files that follow their own header (`cfg_tool.bin`,
  `eq_cfg_hw.bin`) and `size` bytes for entries inside the tone directory; the directory itself covers `size - 32`.
* The `.wtg`/`.wts` tones use an undocumented synthesiser format and are not editable yet.
* A tone's sound is recognised from its bytes, not stored anywhere: `tones.same_sound` compares MP3s with
  `global_gain` masked, so "factory / set X at level Y" survives discard, revert and reset. Sets must keep
  the exact frame count of each factory file (`tonesets.FRAMES`) and LAME's flags in `tools/tone_sets.py`
  (CBR 32 kbit/s, 16 kHz mono, `--nores`, no tags) so every frame is `FF F3 48 C4` and independent.
  Imported sets are validated with `tonesets.validate` (same checks) before they are copied; never relax it.

## Conventions

* User-facing text is English inside `_()`, with named `.format()` placeholders; run
  `python tools/i18n_extract.py --update` after changing texts and leave new keys empty: translations are done in batches later (English is shown meanwhile). `--check` and the tests fail only on obsolete keys or broken placeholders; run `--strict` before a release.
* Operations raise `OperationError(code, …)`; front-ends map codes to translated messages (`cli/common.explain`).
* Exit codes: 0 success, 1 error, 2 usage error.

## Development

```sh
python -m unittest discover -s tests -v          # synthetic suite, no hardware
XSPTUNE_REAL_ORIGINAL=/path/original.bin XSPTUNE_REAL_KEY=<your chip key, e.g. 1a2b> python -m unittest tests/test_local_regression.py
python -m xsptune --help
```

Hardware procedures for testing changes: see `docs/safety.md`. When adding a feature, add a synthetic
test, document the format in `docs/formats.md` and mark its verification status honestly.
