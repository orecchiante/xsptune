# XSPtune

**Backup, inspect and tune the Xiaomi Sound Pocket (MDZ-37-DB) Bluetooth speaker.** Turn down the
painfully loud prompt tones or give them a new sound, rename the speaker, adjust its EQ, and return tones,
name and EQ to the values of your first backup at any time. The command is `xsptune`.

> [!NOTE]
> **Other speakers.** The Sound Pocket is built on the JieLi JL701N (BR28) chip, and XSPtune talks
> to the chip, not to anything Xiaomi-specific. Other JL701N/BR28 devices with the same SDK layout
> may work too, but only the Sound Pocket has been tested. XSPtune always makes a full backup first
> and refuses to write when the flash layout or firmware is not one it recognises. See
> [Other devices](docs/platforms.md#other-devices).

> [!WARNING]
> This tool rewrites parts of your speaker's flash memory. It verifies every step and refuses to
> touch anything but tones, settings and EQ, yet you use it at your own risk. Read
> [docs/safety.md](docs/safety.md) first. Not affiliated with Xiaomi or JieLi.

[Leer en español](README.es.md)

## What it can do

| Feature | Status on the reference unit |
|---|---|
| Full raw backup of the 1 MiB flash | ✅ verified |
| Lower prompt tones (per tone, in 1.5 dB steps) | ✅ verified (−12 and −18 dB) |
| Replace prompt tones with a sound set: XSPtune's own (Soft, Classic, Crystal, Minimal) or your own | ✅ verified (Soft); your own sets use the same write path |
| Rename the Bluetooth speaker | ✅ verified |
| Adjust EQ (global gain and bands) | ✅ verified |
| Restore any of the above to the original | ✅ verified |
| Tone volume / default volume / auto-off settings | ❌ ignored by this firmware (compiled out) |

See [docs/formats.md](docs/formats.md) for why, and what every byte means.

## Install

Download the launcher for your system from the [latest release](../../releases/latest):

| System | File | Status |
|---|---|---|
| macOS (Apple Silicon or Intel) | `XSPtune-X.Y.Z-macOS.zip` → drag `XSPtune.app` to Applications | Tested (Apple Silicon) |
| Linux | `XSPtune-X.Y.Z-Linux.tar.gz` → run `xsptune/xsptune-launcher.sh` | Untested |
| Windows 10/11 | `XSPtune-X.Y.Z-Windows.zip` → run `XSPtune\XSPtune.cmd` | Experimental |

The launcher is a few KB: **XSPtune bundles no Python, Qt or libusb.** The first time you open it, a terminal
window explains what it will do and, after you press Enter, installs from official sources:
[uv](https://docs.astral.sh/uv/) (Astral's Python installer, only if missing), then Python 3.13, Qt and XSPtune
with `uv tool install` (about 200 MB, once, into your user folder; no administrator password). Later starts
open XSPtune directly. Linux gets an applications-menu entry and Windows a Start-menu shortcut.

The launchers are not signed (that needs a paid Apple/Microsoft account), so the system warns the first time:
* macOS: open `XSPtune.app`, then System Settings → Privacy & Security → **Open Anyway**.
* Windows: SmartScreen → **More info** → **Run anyway**.

Uninstall with `uv tool uninstall xsptune` and delete the launcher. Your backups in `~/.xsptune` stay; delete
that folder too if you no longer need them (it holds your Bluetooth pairings).

### What XSPtune needs from your system

These are installed separately too, so they stay up to date. **Help → Requirements…** checks them, opens a
terminal with the official install command, or links to the official page; it also opens by itself at
start-up when something required is missing.

* A USB-C data cable.
* For backing up and writing (maintenance mode): **libusb** and administrator rights for XSPtune's small
  USB helper (see [docs/platforms.md](docs/platforms.md#administrator-rights)). XSPtune itself never runs as root.
  * macOS: `brew install libusb` ([Homebrew](https://brew.sh)) and Apple's Command Line Tools
    (`xcode-select --install`), whose Python runs the helper. The first backup installs the helper in
    `/Library/Application Support/XSPtune/usb-helper`; you type your password in Terminal through `sudo`.
  * Linux: `libusb-1.0-0` and polkit (`pkexec`), or [the udev rule](docs/platforms.md) (no password needed).
  * Windows: `libusb-1.0.dll` and the WinUSB driver for `4c4a:3442` (Zadig).
* Only to create your own sound sets: `ffmpeg` and `lame`.

### From source

Python 3.11+ (tested with 3.11, 3.13 and 3.15): `uv tool install '.[gui]'`, `pipx install '.[gui]'` or
`pip install '.[gui]'` from a clone; `xsptune` is the command line and `xsptune-gui` the app.

## Graphical interface

The launcher opens the app (from a source install: `xsptune gui` or `xsptune-gui`). It has the same features with a few extras: an equalizer with a live frequency-response curve, a
▶ button to hear each prompt tone with the sound and level you picked before writing it, a list of
prepared changes you can discard one by one, and a review screen that lists exactly what will be
written. Tones → Sets ▾ → **Create with AI…** writes instructions for an AI agent to make a sound set
for you (see below). For the backup and write steps only its USB helper needs administrator rights: on macOS a
Terminal window opens where you type your password, so XSPtune never sees it; on Linux polkit asks. You can
cancel until the password is accepted; once the speaker is open, the backup or write runs to its end, XSPtune
comes back to the front and the Terminal window closes by itself a few seconds later. The app, your files and
its log stay with your normal user.

## Quick start

Connect the speaker with a USB data cable and turn it on. Run `xsptune` at any time to see where you are
and what to do next.

```sh
xsptune backup                 # first time: full backup, kept as your factory reference
xsptune show                   # tones, Bluetooth name and EQ
xsptune tones -12              # every prompt tone 12 dB quieter than the original
xsptune name "Kitchen speaker" # optional
xsptune apply                  # shows the plan, asks for confirmation, writes and verifies
```

`backup` and `apply` switch the speaker to maintenance mode by themselves and ask for your password (for the
USB helper only; do not run `xsptune` itself with `sudo`).
When they finish, unplug the cable, wait about 10 seconds and turn the speaker on with its power button. Changed your mind? `xsptune reset all`,
then `xsptune apply`.

## Sound sets

The speaker's prompt tones can be replaced by a **sound set**. XSPtune ships four original sets (Soft,
Classic, Crystal and Minimal), synthesised for this speaker and calibrated so every tone sounds equally
loud through it. Pick one in Tones (or `xsptune sounds soft`), listen with ▶, then review and write.

You can also make your own set, from a description or from your own audio, alone or with an AI agent
(Codex, Claude Code…): `xsptune sets guide` prints the guide, and in the app Tones → Sets ▾ →
**Create with AI…** copies ready-made instructions. Sets are made in `~/Documents/XSPtune/Sets`, and
XSPtune offers new ones there for import. Every imported set is validated byte by byte before it can be
used: each tone must match the size and format of the factory file it replaces. Making a set needs
`lame` and `ffmpeg`; importing and using one does not. Credits for third-party material in a set (for
example CC BY samples) are kept with it and shown in the app.

Incoming-call and number tones use another format and cannot be replaced yet.

## Commands

| Command | Needs | Description |
|---|---|---|
| *(no command)* | — | Shows the speaker state, your backups and the next step |
| `doctor` | — | Checks Python, libusb, permissions and the connection, and says how to fix problems |
| `status` | speaker connected | Detects the speaker and prints firmware information |
| `maintenance` | normal mode | Switches to the BR28 USB loader (`backup` and `apply` do it for you) |
| `backup` | speaker connected, admin | Reads the whole flash; first backup is stored as `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Shows the working image (pending changes if any) |
| `tones DB [--only NAME…]` | — | Stages a level relative to the tone's sound at full level (≤ 0, multiple of 1.5) |
| `sounds SOUND [--only NAME…]` | — | Stages a sound for the tones: `original` or a set (`xsptune sets list`); levels are kept |
| `sets list\|guide\|folder` | — | Lists sound sets, prints the guide to make one, prints the sets folder |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | Makes a set from a recipe or from audio files |
| `sets import [PATH]` / `sets remove KEY` | — | Imports a set (without a path: the new ones in the sets folder) / removes an imported set |
| `name TEXT` | — | Stages a new Bluetooth name (1–31 bytes) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Stages EQ changes |
| `reset {all,tones,name,eq}` | — | Stages a return to the original |
| `plan` | — | Lists pending changes, sectors and CRC status |
| `apply [--yes]` | speaker connected, admin | Shows the plan, asks for confirmation, writes and verifies (`--yes` skips the question) |
| `discard` | — | Drops pending changes |
| `gui` | `[gui]` extra | Opens the graphical interface |
| `language [CODE\|auto]` | — | Shows or sets the language |
| `adopt-original FILE` | — | Uses an older full backup as the factory reference (if you modified the speaker before using xsptune) |

### Language

XSPtune follows your system language and ships in the ten most-spoken languages: English, 中文 (简体),
हिन्दी, Español, العربية, Français, বাংলা, Português, Русский and Bahasa Indonesia.

```sh
xsptune language            # show the current language and the available ones
xsptune language fr         # use French from now on
xsptune language auto       # follow the system again
xsptune --lang es show      # Spanish for this command only
```

English and Spanish are reviewed by the maintainers; the other catalogs were drafted with AI help and
corrections from native speakers are very welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

Your data lives in `~/.xsptune/<flash-id>-<chip-key>/` (override with `XSPTUNE_HOME`). It contains
vendor firmware and personal data (pairings, MAC address): **never share these files.**

## How it works

The speaker exposes JieLi's configuration protocol over USB serial in normal mode, and a ROM USB
loader in maintenance mode. XSPtune reads and writes the flash through the loader, so every write is
verified immediately. Edits are computed offline on a decrypted copy of the image, CRCs are
recomputed, and only the 4 KiB sectors that differ are written. Details:
[docs/protocol.md](docs/protocol.md) · [docs/formats.md](docs/formats.md) · [AGENTS.md](AGENTS.md).

## Credits

* [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) and
  [kagaimiq/jielie](https://kagaimiq.github.io/jielie/) for the loader protocol and chip documentation.
* JieLi's public JL701N SDK for the file formats.
* XSPtune's own sound sets are synthesised from scratch by `tools/tone_sets.py` (no samples, no factory
  audio); the speaker's factory tones are never included.

The JieLi loader binary is downloaded from jl-uboot-tool at a pinned commit and checked by SHA-256;
it is not distributed with XSPtune. Licensed under the [MIT License](LICENSE).
