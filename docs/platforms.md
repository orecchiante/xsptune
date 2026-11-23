# Platform notes

| | Normal mode (serial) | Maintenance mode (USB loader) | Status |
|---|---|---|---|
| macOS | `/dev/cu.usbmodem*`, no extra drivers | libusb captures the device from the mass-storage driver; needs root | Tested (Apple Silicon) |
| Linux | `/dev/ttyACM*`; add yourself to `dialout` | libusb detaches `usb-storage`; root or the udev rule below | Untested |
| Windows | `COMx` (built-in CDC driver, Windows 10+) | Install the WinUSB driver for `4c4a:3442` with Zadig; `libusb-1.0.dll` on PATH | Experimental |

## Administrator rights

XSPtune (CLI and GUI) never runs as root, and refuses to when started with `sudo`. Only capturing the
USB loader needs root, so only a small USB helper (`src/xsptune/usbhelper.py`, standard library only) is
started with administrator rights. Backups, the workspace and the log stay with your account:

* The helper is installed once, by the same authorisation as the first backup or write, into a root-owned
  folder: `/Library/Application Support/XSPtune/usb-helper` (macOS) or `/usr/local/lib/xsptune/usb-helper`
  (Linux). The files are checked against their SHA-256 before they are moved into place, and again (with
  their ownership and permissions) every time the helper starts. It is reinstalled automatically when an
  XSPtune update changes it.
* It runs with a Python whose files are root-owned: on macOS the one in Apple's Command Line Tools
  (`xcode-select --install`), on Linux `/usr/bin/python3`, as `python -I -S -B` with an empty environment.
  A Homebrew or virtual-environment Python is never used as root.
* On macOS it loads its own copy of libusb, taken from Homebrew at installation and accepted only if it
  depends on system libraries alone; on Linux a root-owned system libusb. It never searches home folders.
* It talks to XSPtune through a Unix socket in a private folder; each side checks the other's user id.
  It reads at most 64 KiB per request and only erases or writes 4 KiB sectors that XSPtune approved,
  above the boot area, through the loader's command filter.

| | How the helper is authorised |
|---|---|
| macOS | a Terminal window runs `sudo` (GUI) or `sudo` asks in your terminal (CLI): XSPtune never sees the password |
| Linux | `pkexec` (GUI) or `sudo` (CLI); with the udev rule below and `XSPTUNE_NO_SUDO=1`, no helper or password is needed |
| Windows | no elevation; the WinUSB driver (Zadig) gives access |

On macOS the system password dialog (`osascript … with administrator privileges`) cannot be used: its
helper runs outside your login session, where macOS refuses to hand the speaker over from its USB disk
driver (`LIBUSB_ERROR_OTHER`).

**Cancelling.** Until the helper connects (that is, until the password is accepted) the request can be
cancelled and nothing is read or written; a password typed later only starts a helper that finds nothing
to connect to. Once the speaker is open the operation runs to its end: the helper ignores hang-up and
Ctrl-C, and the GUI keeps showing the operation until its real result is known. A write that stops
half-way (cable pulled, crash) is reported as such and resumes on the next write.

To remove the helper: `sudo rm -rf "/Library/Application Support/XSPtune"` (macOS) or
`sudo rm -rf /usr/local/lib/xsptune` (Linux).

Tone preview uses QtMultimedia when available, otherwise `afplay` (macOS) or `ffplay`/`mpg123`/`mpv`/`paplay`.

## Linux udev rule (optional, avoids running as root)

`/etc/udev/rules.d/60-xsptune.rules`:

```
SUBSYSTEM=="usb", ATTRS{idVendor}=="4c4a", ATTRS{idProduct}=="3442", MODE="0660", TAG+="uaccess"
SUBSYSTEM=="tty", ATTRS{idVendor}=="4c4a", ATTRS{idProduct}=="4a55", MODE="0660", TAG+="uaccess"
```

Then `sudo udevadm control --reload-rules` and reconnect. Set `XSPTUNE_NO_SUDO=1` so XSPtune opens the
loader itself instead of starting the USB helper. Detaching the kernel driver may still require root on some
distributions; then leave the variable unset and use the helper.

## Other devices

XSPtune is built and tested for one device: the Xiaomi Sound Pocket (MDZ-37-DB, firmware
`JL701N_V1.4.2-@20231030`, flash ID `0x856014`, 1 MiB). Nothing in it is Xiaomi-specific, though:
it talks to the JieLi JL701N (BR28) chip through JieLi's own USB protocols and reads the standard
JieLi SDK file system. Other speakers and earbuds on the same chip and SDK may therefore work.

What protects an untested device:

* `xsptune backup` only reads. It is always safe to try, and its output tells you whether the
  layout (file system, tone directory, `cfg_tool.bin`, `eq_cfg_hw.bin`) was recognised.
* The chip key is read from each unit, never assumed.
* Writes are limited to the sectors that hold tones, settings and EQ, and are refused when the
  firmware or layout is unknown (`unsupported_firmware`).

If you try another device, please open an issue with the output of `xsptune doctor` and
`xsptune show` (they contain no personal data). Do not attach backups: they hold your pairings.
