# Security policy

Use the latest XSPtune release when testing a security issue. Only the latest release receives fixes.

## What runs with administrator rights

XSPtune itself never runs as root. Only its USB helper (`src/xsptune/usbhelper.py`) does, from a
root-owned installation that is verified by SHA-256 each time it starts, with a root-owned Python and an
empty environment; see [docs/platforms.md](docs/platforms.md#administrator-rights). Ways to make that
helper run code or load libraries an unprivileged user controls, to read or write files, or to write
flash sectors XSPtune did not approve, are security issues. So is any way for XSPtune to write outside
the tone, configuration and EQ sectors.

## Reporting

Report security issues privately using **Report a vulnerability** in the repository's **Security**
tab. Include the XSPtune version or commit, your OS and Python version, the speaker model and the
impact you observed. Describe what happened using synthetic data or redacted excerpts.

Keep raw flash images, factory audio, firmware, pairing data, Bluetooth addresses, chip keys and
serial numbers out of reports. For potential speaker damage, stop writing and keep a local copy of
your existing backups. See [hardware safety](docs/safety.md) for what to do after an interrupted
write.

Use GitHub Issues for ordinary bugs after checking that any attached log is free of personal
and device-specific information.
