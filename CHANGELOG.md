# Changelog

## 0.1.1 — 2026-11-30

* **Launchers carry XSPtune**: each launcher includes XSPtune's own package and checks its SHA-256 before
  installing it, so it no longer depends on the release page or the repository's address. Python and Qt are
  still downloaded from their official sources on first start.
* **Dependencies capped at their current major versions** (`PySide6-Essentials<7`, `pyserial<4`), so a future
  incompatible release cannot break new installs.

## 0.1.0 — 2026-11-30

First public release. Customize the prompt tones (level and sound), Bluetooth name and equalizer of the Xiaomi
Sound Pocket, with a full backup before the first change, verified sector writes and a return to the original
values. Desktop app and command line; macOS tested on the speaker, Linux and Windows covered by automated tests.

* **Install with a few-KB launcher, nothing bundled.** Each release carries launchers for macOS (`XSPtune.app`),
  Linux and Windows plus XSPtune's wheel. On first start the launcher explains what it will do and installs uv
  (official installer), then Python 3.15, Qt and XSPtune with `uv tool install`, in a visible terminal and into
  the user's folder. `tools/build_launchers.py --repo OWNER/NAME` builds them.
* **Windows**: the release also carries `XSPtune.exe`, a launcher with XSPtune's icon that opens no console
  window, next to `XSPtune.cmd`. Releases are built and published by GitHub Actions when a `vX.Y.Z` tag is pushed.
* **Uninstall** from the app (Help → Uninstall XSPtune…): removes XSPtune and what its launcher added, moves
  XSPtune.app to the Trash on macOS, and asks whether to delete the backups (kept by default).
* **Requirements window** (Help → Requirements…, and at start-up when something required is missing): checks
  libusb, Apple's Command Line Tools, polkit, the WinUSB driver and ffmpeg/lame, and runs the official install
  command in a visible terminal or opens the official page.
* **Help section** in the sidebar (also Help → XSPtune Help, ⌘?): answers to common problems by topic, with
  collapsible questions, numbered steps, only this system's instructions and the related action as a button.
* **Interface**: sidebar icons; the version at the foot of the sidebar; one slider design everywhere; on macOS
  the current system look with any Python build (uv's Python makes AppKit use its older look otherwise).
* **Translations** complete in all nine languages.
* **macOS password window**: XSPtune comes back to the front once the password is accepted, and the Terminal
  window closes by itself a few seconds after it finishes.
* **Security: administrator rights only for a USB helper.** XSPtune no longer runs the CLI (or a temporary
  copy of it) as root, with `PYTHONPATH` or a root-owned log. A small helper, installed once into a root-owned
  folder and verified by SHA-256 on every start, runs with the system's Python and its own libusb copy and
  only reads and writes flash sectors for XSPtune; files and logs stay with the user. `sudo xsptune …` is
  refused. macOS needs Apple's Command Line Tools for the helper's Python.
* **Cancelling** is possible only until the helper connects; afterwards the GUI shows the operation until its
  real result. Interrupted writes are reported as such and logged in the device history.
* **Write integrity**: one fixed copy of current/pending/original per run, a write map derived from the
  validated factory reference, a stricter identity check (boot area and application directory), every planned
  sector checked before the first erase, progress committed sector by sector, and a lock against concurrent
  operations. Image parsing checks sizes, overlaps and bounds.
* **Backups** are accepted as `current.bin`/`original.bin` only after two identical full reads, a valid layout
  and valid checksums; others are kept as `-rejected`. Workspace files are created private (600/700) and
  replaced atomically; links are refused. The loader download is size- and host-checked.
* **Sets**: imports refuse links and oversized files; `sets convert` runs FFmpeg on local files only, with a
  time limit and a bounded decoded length.
* Python 3.11 or newer (3.10 reached end of life in October 2026); build requires setuptools ≥ 84.2.1.

* **Sound sets**: replace the prompt tones with XSPtune's own sets (Soft, Classic, Crystal, Minimal),
  synthesised for the speaker and calibrated so every tone sounds equally loud through it (loudness measured
  through a model of the driver, not by peak). A tone's sound is recognised from its audio, so levels,
  discarding and restoring keep working. `xsptune sounds`.
* **Your own sets**: `xsptune sets design` (from a JSON recipe) and `sets convert` (from audio files) make
  sets in `~/Documents/XSPtune/Sets` with a preview; the app offers new sets there for import, takes sets
  dropped onto Tones, and validates every set byte by byte before using it. **Create with AI…** copies
  instructions for an AI agent; `xsptune sets guide` prints the guide. Sets keep their author, credits and
  README. Needs `lame` and `ffmpeg` only to make sets.
* GUI: prepared changes can be discarded one by one; the first run starts with the backup; the system accent
  colour, segmented equalizer tabs, Hz/kHz labels, equalizer that fits a ten-band speaker, visible name
  validation, clearer write result, keyboard shortcuts (⌘1–⌘4, ⌘↩) and a new icon.
* Tones can no longer clip `global_gain` below zero on very quiet frames (they are floored instead).

* **Graphical interface** (`pip install '.[gui]'`, `xsptune gui`): home with speaker status and backups,
  tones with preview, equalizer with response curve, Bluetooth name, review-before-write dialog, progress
  for backup and apply, language menu (right-to-left for Arabic). Privileged steps run as a separate CLI process.
* `edits` module: offline edits shared by CLI and GUI.
* **Renamed to XSPtune** (command `xsptune`, package `xsptune`, variables `XSPTUNE_*`). The
  project focuses on the Xiaomi Sound Pocket; other JL701N/BR28 devices are documented as untested.
* Guided CLI: `xsptune` alone shows the next step; `backup`/`apply` switch modes and ask for confirmation.
* `xsptune doctor`. Ten languages (en, zh, hi, es, ar, fr, bn, pt, ru, id); `xsptune language` saves the
  choice, `--lang` overrides it for one command.
* `operations` module shared by all front-ends; resumable writes (`in_progress` sector).
* Test-suite with a fault-injecting fake loader.
