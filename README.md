# <img src="src/xsptune/gui/resources/xsptune.png" alt="" width="48" height="48" align="top"> XSPtune

[![Checks](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml/badge.svg)](https://github.com/orecchiante/xsptune/actions/workflows/checks.yml)
[![Latest release](https://img.shields.io/github/v/release/orecchiante/xsptune)](https://github.com/orecchiante/xsptune/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Customize the prompt tones, Bluetooth name and equalizer of the Xiaomi Sound Pocket speaker.

**English** · [简体中文](docs/readme/README.zh.md) · [हिन्दी](docs/readme/README.hi.md) · [Español](docs/readme/README.es.md) · [العربية](docs/readme/README.ar.md) · [Français](docs/readme/README.fr.md) · [বাংলা](docs/readme/README.bn.md) · [Português](docs/readme/README.pt.md) · [Русский](docs/readme/README.ru.md) · [Bahasa Indonesia](docs/readme/README.id.md)

![Screenshot of XSPtune's Tones screen: a sound and level for all prompt tones, and a list of each tone with its sound, level and a play button.](docs/images/xsptune-tones.png)

XSPtune is a desktop app and a command-line tool for the Xiaomi Sound Pocket (MDZ-37-DB). It changes the
prompt tones (the short sounds the speaker plays when it turns on, connects or runs low on battery), the
Bluetooth name and the equalizer. These settings are stored in the speaker's flash memory, so before the first
change XSPtune makes a full backup, checks every write against it and can return everything to those values.

> [!WARNING]
> XSPtune writes to the speaker's flash memory. It checks every step and changes nothing but prompt tones,
> name and equalizer, but you use it at your own risk. Read [Safety and recovery](docs/safety.md) first.
> XSPtune is not affiliated with Xiaomi or JieLi.

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Sound sets](#sound-sets)
- [Languages](#languages)
- [Your data](#your-data)
- [Other speakers](#other-speakers)
- [How it works](#how-it-works)
- [Support](#support)
- [Contributing](#contributing)
- [Credits](#credits)
- [License](#license)

## Features

| Feature | Status on the reference speaker |
|---|---|
| Lower the prompt tones, each one or all, in 1.5 dB steps | ✅ Verified (−12 and −18 dB) |
| Replace the prompt tones with a sound set: one of XSPtune's four or your own | ✅ Verified (Soft set; other sets use the same steps) |
| Change the Bluetooth name | ✅ Verified |
| Adjust the equalizer (overall level and bands) | ✅ Verified |
| Return any of the above to the values of your first backup | ✅ Verified |
| Full backup of the 1 MiB flash memory, made before the first change | ✅ Verified |
| Prompt-tone volume, default volume and auto-off time | ❌ Not available: the speaker's firmware ignores them |

[File formats](docs/formats.md) explains each item in detail.

## Requirements

| System | Status |
|---|---|
| macOS 12 or later (Apple Silicon or Intel) | Tested with the speaker on Apple Silicon |
| Linux | Automated tests only |
| Windows 10 or 11 | Experimental; automated tests only |

You also need a USB-C **data** cable (some cables only charge) and, to back up and write:

- **macOS:** [libusb](https://libusb.info) (through [Homebrew](https://brew.sh): `brew install libusb`) and
  Apple's Command Line Tools (`xcode-select --install`).
- **Linux:** `libusb-1.0-0` and polkit (`pkexec`), or the [udev rule](docs/platforms.md).
- **Windows:** `libusb-1.0.dll` and the WinUSB driver, installed with [Zadig](https://zadig.akeo.ie).

Creating your own sound sets also needs `ffmpeg` and `lame`. In the app, **Help → Requirements…** checks all of
these and opens the official install command or page for anything missing.

## Installation

1. Download the file for your system from the [latest release](https://github.com/orecchiante/xsptune/releases/latest):
   - macOS: `XSPtune-X.Y.Z-macOS.zip`. Unzip it and move **XSPtune.app** to Applications.
   - Linux: `XSPtune-X.Y.Z-Linux.tar.gz`. Extract it and run `xsptune/xsptune-launcher.sh`.
   - Windows: `XSPtune-X.Y.Z-Windows.zip`. Extract it and open `XSPtune.exe` (`XSPtune.cmd` does the same
     as a plain script you can read).
2. Open it. The first time, a terminal window explains what it will install and waits for you to press Enter.
   It then installs [uv](https://docs.astral.sh/uv/) (Astral's Python installer, if it is missing) and
   XSPtune, which comes inside the download; uv downloads Python and Qt from their official sources. Everything
   goes into your user folder, without administrator rights. This downloads about 200 MB, once. Later starts
   open XSPtune directly.

The launchers carry XSPtune (about 0.6 MB) but no third-party software, so Python, Qt and libusb stay up to
date.
They are not signed, so the system warns the first time:

- **macOS:** open XSPtune.app once, then choose System Settings → Privacy & Security → **Open Anyway**.
- **Windows:** in the SmartScreen message, choose **More info** → **Run anyway**.

To uninstall, choose **Help → Uninstall XSPtune…** in the app. XSPtune closes and a terminal window removes
it and its shortcuts (on macOS, XSPtune.app goes to the Trash), then asks whether to delete your backups; by
default they are kept in `~/.xsptune`. uv stays installed because other programs may use it; the
[uv documentation](https://docs.astral.sh/uv/getting-started/installation/#uninstallation) explains how to remove it.

<details>
<summary>Install from source</summary>

With Python 3.11 or later (tested with 3.11 and 3.15), from a clone of this repository:

```sh
uv tool install '.[gui]'
```

`pipx install '.[gui]'` and `pip install '.[gui]'` also work. `xsptune` is the command-line tool and
`xsptune-gui` the app.

</details>

## Usage

### App

1. Connect the speaker with a USB data cable and turn it on.
2. On **Home**, choose **Make the first backup**. XSPtune keeps it as your factory reference.
3. Change the prompt tones in **Tones**, the equalizer in **Equalizer** or the Bluetooth name in **Name**.
   Nothing reaches the speaker yet; ▶ plays each prompt tone as it will sound.
4. Choose **Review and write…**, check the list of changes and write them.
5. Unplug the cable, wait about 10 seconds and turn the speaker on with its power button.

Backing up and writing need administrator rights for XSPtune's small USB helper only. On macOS a Terminal
window asks for your password, so XSPtune never sees it; on Linux the system asks. The app, your files and
its log stay with your user account. [Administrator rights](docs/platforms.md#administrator-rights) explains
the details.

![Screenshot of XSPtune's Equalizer screen: a frequency-response curve above an overall level slider and ten band sliders.](docs/images/xsptune-equalizer.png)

**Help** in the sidebar answers common problems.

### Command line

Run `xsptune` on its own to see the speaker's state and the next step.

```sh
xsptune backup                  # full backup; the first one is your factory reference
xsptune show                    # current prompt tones, Bluetooth name and equalizer
xsptune tones -12               # every prompt tone 12 dB below the original
xsptune name "Kitchen speaker"  # new Bluetooth name
xsptune apply                   # shows the changes, asks for confirmation, writes and verifies
```

`backup` and `apply` switch the speaker to maintenance mode (the mode used to read and write its memory) and
ask for your password for the USB helper. Do not run `xsptune` itself with `sudo`. To undo every change, run
`xsptune reset all` and then `xsptune apply`.

<details>
<summary>All commands</summary>

| Command | Needs | Description |
|---|---|---|
| *(no command)* | — | Shows the speaker's state, your backups and the next step |
| `doctor` | — | Checks Python, libusb, permissions and the connection, and explains how to fix problems |
| `status` | Speaker connected | Detects the speaker and shows firmware information |
| `maintenance` | Normal mode | Switches to the USB loader (`backup` and `apply` do this themselves) |
| `backup` | Speaker connected, password | Reads the whole flash memory; the first backup is stored as `original.bin` |
| `show [tones\|config\|eq] [--json]` | — | Shows the current values, including pending changes |
| `tones DB [--only NAME…]` | — | Sets a level relative to the full level (≤ 0, a multiple of 1.5) |
| `sounds SOUND [--only NAME…]` | — | Sets a sound: `original` or a sound set (`xsptune sets list`); levels are kept |
| `sets list\|guide\|folder` | — | Lists sound sets, shows the guide to make one, shows the sets folder |
| `sets design RECIPE` / `sets convert --name N TONE=FILE…` | lame, ffmpeg | Makes a sound set from a recipe or from audio files |
| `sets import [PATH]` / `sets remove KEY` | — | Imports a sound set (without a path: the new ones in the sets folder) or removes one |
| `name TEXT` | — | Sets a new Bluetooth name (1–31 bytes) |
| `eq {main,eq2,post} [--global DB] [--band N:DB]` | — | Sets equalizer values |
| `reset {all,tones,name,eq}` | — | Returns values to the factory reference |
| `plan` | — | Lists pending changes, the sectors to write and checksum status |
| `apply [--yes]` | Speaker connected, password | Shows the plan, asks for confirmation, writes and verifies (`--yes` skips the question) |
| `discard` | — | Discards pending changes |
| `gui` | GUI installed | Opens the app |
| `language [CODE\|auto]` | — | Shows or sets the language |
| `adopt-original FILE` | — | Uses an older full backup as the factory reference |

</details>

## Sound sets

A sound set replaces the speaker's prompt tones. XSPtune includes four original sets (Soft, Classic, Crystal
and Minimal), synthesized for this speaker and calibrated so that every tone sounds equally loud through it.
Choose one in **Tones** or with `xsptune sounds soft`.

You can also make your own set from a description or from your own audio files, by yourself or with an AI
agent. **Tones → Sets → Create with AI…** copies ready-made instructions, and `xsptune sets guide` shows the
full guide ([Custom sound sets](docs/custom-sets.md)). Sets are created in `~/Documents/XSPtune/Sets`, and
XSPtune offers to import the new ones it finds there. Before a set can be used, XSPtune checks that each tone
has the exact size and format of the factory file it replaces.

The incoming-call and number tones use another format and cannot be replaced yet.

## Languages

XSPtune follows the system language and is available in English, 中文 (简体), हिन्दी, Español, العربية,
Français, বাংলা, Português, Русский and Bahasa Indonesia.

```sh
xsptune language fr      # use French from now on
xsptune language auto    # follow the system language again
```

English and Spanish are reviewed by the maintainers. The other translations were drafted with the help of AI;
corrections from native speakers are welcome (see [Contributing](CONTRIBUTING.md)).

## Your data

Backups and settings are stored in `~/.xsptune/` (another folder can be set with `XSPTUNE_HOME`). Backups
contain the manufacturer's firmware and personal data such as Bluetooth pairings and the MAC address.
**Do not share them**, including when you report a problem.

## Other speakers

The Sound Pocket uses the JieLi JL701N (BR28) chip, and XSPtune works with the chip, not with anything
specific to Xiaomi. Other speakers with the same chip and SDK layout may work, but only the Sound Pocket has
been tested. XSPtune always makes a full backup first and refuses to write when it does not recognize the
memory layout or the firmware. [Other devices](docs/platforms.md#other-devices) has the details.

## How it works

In normal mode the speaker exposes JieLi's configuration protocol over USB serial; in maintenance mode it
exposes a USB loader in its ROM. XSPtune reads and writes the flash memory through the loader, so every write
is verified immediately. Changes are prepared on a decrypted copy of the memory, checksums are recalculated,
and only the 4 KiB sectors that differ are written. [Protocol](docs/protocol.md) and
[File formats](docs/formats.md) describe each step.

## Support

- Common problems: **Help** in the app's sidebar.
- Questions and bug reports: [GitHub issues](https://github.com/orecchiante/xsptune/issues). Include what you did,
  your system and XSPtune's version (shown at the bottom of the sidebar), but never your backups.
- Security issues: see [Security policy](SECURITY.md).

## Contributing

Translations, testing on Linux and Windows, and reports from other JL701N speakers are welcome.
[Contributing](CONTRIBUTING.md) explains how to run the tests and what never to attach to a report;
[AGENTS.md](AGENTS.md) maps the code and its safety rules.

## Credits

- [kagaimiq/jl-uboot-tool](https://github.com/kagaimiq/jl-uboot-tool) and
  [kagaimiq/jielie](https://kagaimiq.github.io/jielie/), for the loader protocol and the chip documentation.
- JieLi's public JL701N SDK, for the file formats.

XSPtune's sound sets are synthesized from scratch by `tools/tone_sets.py`; they contain no samples and no
factory audio. The speaker's factory tones are never included. JieLi's loader is downloaded from
jl-uboot-tool at a fixed commit and checked by SHA-256; it is not distributed with XSPtune.

## License

[MIT](LICENSE) © XSPtune contributors.
