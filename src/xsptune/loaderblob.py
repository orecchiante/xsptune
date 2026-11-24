"""Fetch and verify JieLi's BR28 USB loader (``br28loader.bin``).

The binary belongs to JieLi and is not redistributed by xsptune. It is downloaded once from the
kagaimiq/jl-uboot-tool repository at a pinned commit and checked against a known SHA-256 (also checked
again by :class:`~xsptune.transport.uboot.Loader` and by the USB helper before it reaches the speaker).
Reads and downloads are bounded to the loader's exact size.
"""
from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

from .transport.uboot import LOADER_SHA256 as SHA256
from .transport.uboot import LOADER_SIZE
from .workspace import _private_file, private_dir, private_write

COMMIT = "adb3f18889e88ac512ce0a3c4d8cc3d3cb30696a"
URL = f"https://raw.githubusercontent.com/kagaimiq/jl-uboot-tool/{COMMIT}/data/loaderblobs/usb/br28loader.bin"
HOST = "https://raw.githubusercontent.com/"

__all__ = ["COMMIT", "URL", "SHA256", "LOADER_SIZE", "get"]


def _read(path: Path) -> bytes:
    if not path.is_file():
        raise RuntimeError("Choose a regular br28loader.bin file")
    with path.open("rb") as f:
        return f.read(LOADER_SIZE + 1)


def _download() -> bytes:
    with urllib.request.urlopen(URL, timeout=30) as r:
        if not r.geturl().startswith(HOST):
            raise RuntimeError("br28loader.bin download was redirected to another site; refusing it")
        length = r.headers.get("Content-Length")
        if length is not None and (not length.isdigit() or int(length) != LOADER_SIZE):
            raise RuntimeError("br28loader.bin download has an unexpected size; refusing it")
        return r.read(LOADER_SIZE + 1)


def _verified(data: bytes) -> bool:
    return len(data) == LOADER_SIZE and hashlib.sha256(data).hexdigest() == SHA256


def get(cache_dir: Path, explicit: str | None = None) -> bytes:
    if explicit:
        data = _read(Path(explicit))
    else:
        private_dir(cache_dir)
        path = cache_dir / "br28loader.bin"
        if path.exists() or path.is_symlink():
            try:
                _private_file(path)
            except (RuntimeError, OSError):
                # Left by an older version that ran as root, or a link: never read it. The folder is
                # private and ours, so the entry can be removed and the loader fetched again.
                path.unlink(missing_ok=True)
        if path.exists():
            data = _read(path)
        else:
            data = _download()
            if _verified(data):
                private_write(path, data)
    if not _verified(data):
        raise RuntimeError("br28loader.bin failed the SHA-256 check; refusing to use it")
    return data
