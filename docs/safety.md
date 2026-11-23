# Safety and recovery

## What XSPtune will and will not do

* It writes only the sectors that hold prompt tones, `cfg_tool.bin` and `eq_cfg_hw.bin`, and only the
  ones that differ from what is in the flash. Program code, boot area and personal data are never written.
* Before writing a sector it reads it twice and requires it to match the last backup (`current.bin`).
  After erasing it requires the sector to be blank, and after writing it reads it back twice.
* Before the first erase it checks the whole plan: the staged image may only differ inside the tone, `cfg_tool.bin`
  and `eq_cfg_hw.bin` sectors of your factory reference, the speaker must be the same unit (chip key, flash
  ID, boot area and application directory) and every sector to write must match the last backup.
* If anything does not match, it stops. Each verified sector is recorded in `current.bin` as soon as it is
  written, the sector being written is recorded as `in_progress`, and every run, finished or interrupted, is
  logged in `device.json`, so `apply --yes` can resume.
* A backup becomes `original.bin`/`current.bin` only if two full reads agree, the image parses and every
  checksum is valid; otherwise it is kept under `backups/` marked `-rejected` and nothing else changes.
* Only one XSPtune operation at a time can use the speaker and the workspace (a lock in `~/.xsptune`).

## Before you start

1. Make a backup (`xsptune backup`). The first one is stored as `original.bin`: it is your way back.
2. Keep the speaker charged and the cable still while writing.
3. Do not edit files under `~/.xsptune` by hand.

## Leaving maintenance mode

Unplug the cable, wait about 10 seconds and turn the speaker on with its power button.

## If something goes wrong

* **`apply` stopped with "verify failed" or a USB error:** do not unplug. Run `xsptune apply --yes` again,
  or `xsptune reset all` followed by `xsptune apply --yes`.
* **The speaker does not start after unplugging:** as long as it can enter maintenance mode, restore with
  `xsptune reset all` and `xsptune apply --yes`. xsptune never touches the program code, so this is unlikely.

## Cancelling

You can cancel while the password is being asked for; nothing is read or written. Once the speaker is open,
a backup or write runs to its end (see [platforms](platforms.md#administrator-rights)).

## What the factory reference covers

`original.bin` lets XSPtune return the tones, the Bluetooth name and the EQ to their values at your first
backup, which `reset` + `apply` do. XSPtune does not write program code, the boot area or personal data,
so it cannot restore those, and it cannot repair a speaker whose firmware no longer starts.

## Recovery without a working firmware (not yet available)

Today, maintenance mode is entered by a command that the speaker's own firmware executes. The JieLi ROM
also enters its USB loader when it receives the "USB key" `0x16EF` on the D+/D− lines at power-on, which is
what JieLi's update dongle does, or when the flash holds no valid firmware. A Raspberry Pi Pico based
dongle is planned; until it exists and is tested, XSPtune does not modify program code.
