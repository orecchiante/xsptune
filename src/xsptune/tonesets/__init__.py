"""Prompt-tone sets: XSPtune's own (synthesised by ``tools/tone_sets.py``, shipped in this folder) and sets
the user imports (kept in ``<workspace home>/sets``). See ``docs/custom-sets.md`` for the set format.

A set is a folder with ``set.json`` (``{"format": 1, "name": "…", "author": "…", "credits": "…"}``; author and
credits optional: credits name third-party material and its licence, e.g. samples under CC BY) and one
MP3 per tone, named like the factory file (``power_on.mp3``…). Sets may be partial. Every MP3 must already
be in the speaker's exact layout: MPEG-2 Layer III, 16 kHz mono, 32 kbit/s CBR (every frame starts with
``FF F3 48 C4`` and is 144 bytes), independent frames (``main_data_begin`` 0: no bit reservoir), and exactly
``FRAMES[tone]`` frames. :func:`validate` checks all of it before anything is imported.
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path

ORIGINAL = "original"                           # the speaker's factory sound (read from original.bin)
ORDER = ("soft", "classic", "crystal", "minimal")
DIR = Path(__file__).resolve().parent           # built-in sets; tests point this elsewhere
USER_PREFIX = "user-"                           # keys of imported sets, so they never clash with built-in ones
FORMAT = 1
MAX_ZIP = 4 * 1024 * 1024                       # a full set is about 90 KB
MAX_FILE = 256 * 1024                           # any single file of a set (the longest tone is under 14 KB)
MAX_ENTRIES = 64                                # files in a set folder or .zip (a set has at most ~16)
# 144-byte frames of each factory MP3 (the same on every Sound Pocket checked): sets are built to these
FRAMES = {"power_on": 95, "power_off": 47, "bt": 41, "bt_conn": 36, "bt_dconn": 48, "paired": 41,
          "tws_conn": 79, "tws_dconn": 93, "tws_pair": 68, "low_power": 62, "du": 25}
DOCS = {"readme.md", "readme.txt", "license", "license.txt", "license.md"}   # kept with the set when imported
IGNORED = {"set.json", *DOCS}
MAX_DOC = 64 * 1024
MAX_CREDITS = 600


class SetError(ValueError):
    """A set that cannot be imported; ``problems`` lists every reason, one per file."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def user_dir() -> Path:
    """Imported sets (private to XSPtune)."""
    from ..workspace import home
    return home() / "sets"


def inbox_dir() -> Path:
    """The visible sets folder: ``xsptune sets design|convert`` write here by default and the app offers what
    it finds here for import. ``XSPTUNE_SETS`` overrides it."""
    env = os.environ.get("XSPTUNE_SETS")
    return Path(env) if env else Path.home() / "Documents" / "XSPtune" / "Sets"


def _folder(key: str) -> Path:
    return user_dir() / key[len(USER_PREFIX):] if key.startswith(USER_PREFIX) else DIR / key


def available() -> list[str]:
    """Set keys in display order: built-in sets, then imported ones (``user-…``) by name."""
    found = {p.name for p in DIR.iterdir() if p.is_dir() and any(p.glob("*.mp3"))}
    keys = [k for k in ORDER if k in found] + sorted(found - set(ORDER))
    users = user_dir()
    if users.is_dir():
        imported = [USER_PREFIX + p.name for p in users.iterdir() if p.is_dir() and any(p.glob("*.mp3"))]
        keys += sorted(imported, key=lambda k: (title(k) or k).lower())
    return keys


def is_user(key: str) -> bool:
    return key.startswith(USER_PREFIX)


def info(key: str) -> dict:
    """``{"name", "author", "credits", "readme"}`` of an imported set (empty for built-in sets).
    ``readme`` is the path of its README/LICENSE file, if it came with one."""
    if not is_user(key):
        return {}
    folder = _folder(key)
    try:
        data = json.loads((folder / "set.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    doc = next((p for p in sorted(folder.iterdir()) if p.name.lower() in DOCS), None) if folder.is_dir() else None
    return {"name": data.get("name") or key[len(USER_PREFIX):], "author": data.get("author") or "",
            "credits": data.get("credits") or "", "readme": doc}


def title(key: str) -> str | None:
    """Name of an imported set (from its set.json); None for built-in sets (the GUI translates those)."""
    if not is_user(key):
        return None
    try:
        return json.loads((_folder(key) / "set.json").read_text(encoding="utf-8"))["name"]
    except (OSError, ValueError, KeyError, TypeError):
        return key[len(USER_PREFIX):]


def sound(key: str, tone: str) -> bytes | None:
    """The MP3 of ``tone`` (a tone file name such as ``power_on.mp3``) in set ``key``, or None."""
    if "/" in tone or "\\" in tone or tone.startswith("."):
        return None
    path = _folder(key) / tone
    if path.is_symlink() or not path.is_file():
        return None
    try:
        return _read_regular(path, MAX_FILE)
    except SetError:
        return None


# ------------------------------------------------------------------------------------ validation
def check_tone(name: str, data: bytes) -> list[str]:
    """Problems of one tone file (empty list: it fits the speaker exactly)."""
    from .. import tones
    stem = name[:-4]
    frames = FRAMES[stem]
    if len(data) % tones.FRAME_LEN:
        return [f"{name}: {len(data)} bytes is not a whole number of 144-byte frames "
                "(use 16 kHz mono 32 kbit/s CBR, no ID3 tags or Xing/LAME header)"]
    bad = [i // tones.FRAME_LEN for i in range(0, len(data), tones.FRAME_LEN)
           if data[i:i + 4] != tones.FRAME_HEADER]
    if bad:
        return [f"{name}: frame {bad[0]} does not start with FF F3 48 C4 "
                "(must be MPEG-2 Layer III, 16 kHz, 32 kbit/s, mono, no CRC, no padding)"]
    problems = []
    if len(data) != frames * tones.FRAME_LEN:
        problems.append(f"{name}: {len(data) // tones.FRAME_LEN} frames, must be exactly {frames} "
                        f"({frames * tones.FRAME_LEN} bytes, {frames * 0.036:.2f} s)")
    reservoir = [i // tones.FRAME_LEN for i in range(0, len(data), tones.FRAME_LEN) if data[i + 4] != 0]
    if reservoir:
        problems.append(f"{name}: frame {reservoir[0]} uses the bit reservoir (encode with LAME --nores)")
    return problems


def read_manifest(raw: bytes | None) -> dict:
    if raw is None:
        raise SetError(["set.json is missing"])
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise SetError([f"set.json is not valid JSON: {exc}"])
    problems = []
    if not isinstance(data, dict):
        raise SetError(["set.json must be an object"])
    if data.get("format") != FORMAT:
        problems.append(f"set.json: \"format\" must be {FORMAT}")
    name = data.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 40:
        problems.append("set.json: \"name\" must be a text of 1 to 40 characters")
    if "author" in data and (not isinstance(data["author"], str) or len(data["author"]) > 80):
        problems.append("set.json: \"author\" must be a text of at most 80 characters")
    if "credits" in data and (not isinstance(data["credits"], str) or len(data["credits"]) > MAX_CREDITS):
        problems.append(f"set.json: \"credits\" must be a text of at most {MAX_CREDITS} characters")
    if problems:
        raise SetError(problems)
    return data


def validate(files: dict[str, bytes]) -> tuple[dict, dict[str, bytes]]:
    """Check a set given as {file name: bytes}. Returns (manifest, tones) or raises SetError with every
    problem found."""
    manifest_raw = next((v for k, v in files.items() if k.lower() == "set.json"), None)
    problems = []
    try:
        manifest = read_manifest(manifest_raw)
    except SetError as exc:
        problems += exc.problems
        manifest = {}
    found = {}
    for name, data in sorted(files.items()):
        low = name.lower()
        if low in IGNORED:
            continue
        stem = low[:-4] if low.endswith(".mp3") else None
        if stem not in FRAMES or name != f"{stem}.mp3":
            known = ", ".join(f"{t}.mp3" for t in FRAMES)
            problems.append(f"{name}: not a tone of this speaker (expected one of: {known})")
            continue
        problems += check_tone(name, data)
        found[name] = data
    if not found and not problems:
        problems.append("the set has no tone files")
    if problems:
        raise SetError(problems)
    return manifest, found


def _read_regular(path: Path, limit: int) -> bytes:
    """Read a regular file without following a symbolic link, refusing it if it is larger than ``limit``."""
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise SetError([f"{path.name}: not a regular file"])
        if info.st_size > limit:
            raise SetError([f"{path.name}: too large for a sound set"])
        data = f.read(limit + 1)
    if len(data) > limit:
        raise SetError([f"{path.name}: too large for a sound set"])
    return data


def read_source(path: Path) -> dict[str, bytes]:
    """Files of a set folder, a set.json inside one, or a .zip (top folder allowed), as {name: bytes}.

    Bounded: at most ``MAX_ENTRIES`` files of ``MAX_FILE`` bytes each and ``MAX_ZIP`` in total. Symbolic links
    and other special files inside a folder are refused (never followed), as are paths leaving a .zip."""
    path = Path(path)
    if path.name.lower() == "set.json":
        path = path.parent
    if path.is_dir():
        entries = [p for p in sorted(path.iterdir()) if not p.name.startswith(".")]
        if len(entries) > MAX_ENTRIES:
            raise SetError([f"{path.name}: too many files for a sound set"])
        out, total = {}, 0
        for p in entries:
            if p.is_symlink():
                raise SetError([f"{p.name}: links are not accepted in a sound set"])
            if p.is_dir():
                continue                            # e.g. the set's preview/ folder: not part of the set
            out[p.name] = _read_regular(p, MAX_FILE)
            total += len(out[p.name])
            if total > MAX_ZIP:
                raise SetError([f"{path.name}: too large for a sound set"])
        return out
    if path.suffix.lower() != ".zip":
        raise SetError([f"{path.name}: choose a set folder, its set.json or a .zip"])
    data = _read_regular(path, MAX_ZIP)
    out: dict[str, bytes] = {}
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise SetError([f"{path.name}: not a valid .zip"])
    with archive as z:
        infos = z.infolist()
        if len(infos) > 4 * MAX_ENTRIES:
            raise SetError([f"{path.name}: too many files for a sound set"])
        total = 0
        for info in infos:
            if info.is_dir() or "__MACOSX" in info.filename:
                continue
            parts = [p for p in re.split(r"[\\/]", info.filename) if p]
            if any(p in ("..", ".") for p in parts) or info.filename.startswith(("/", "\\")) or ":" in info.filename:
                raise SetError([f"{info.filename}: unexpected path inside the .zip"])
            if stat.S_ISLNK(info.external_attr >> 16):
                raise SetError([f"{info.filename}: links are not accepted in a sound set"])
            if len(parts) > 2:                      # e.g. the set's preview/ folder: not part of the set
                continue
            if info.file_size > MAX_FILE:
                raise SetError([f"{info.filename}: too large for a sound set"])
            total += info.file_size
            if total > MAX_ZIP:
                raise SetError([f"{path.name}: too large once unpacked"])
            if not parts[-1].startswith("."):
                with z.open(info) as member:
                    body = member.read(MAX_FILE + 1)
                if len(body) > MAX_FILE:
                    raise SetError([f"{info.filename}: too large for a sound set"])
                out[parts[-1]] = body
    return out


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:32] or "set"


def install(path: Path, replace: bool = False) -> str:
    """Validate and copy a set into the user's sets folder. Returns its key (``user-…``)."""
    files = read_source(path)
    manifest, found = validate(files)
    docs = {k: v for k, v in files.items() if k.lower() in DOCS and len(v) <= MAX_DOC}
    key = USER_PREFIX + slug(manifest["name"])
    dest = _folder(key)
    if dest.exists() and not replace:
        raise FileExistsError(key)
    from ..workspace import private_dir
    private_dir(user_dir())
    tmp = Path(tempfile.mkdtemp(dir=user_dir(), prefix=".import-"))
    try:
        clean = {"format": FORMAT, "name": manifest["name"].strip()}
        for field in ("author", "credits"):
            if manifest.get(field, "").strip():
                clean[field] = manifest[field].strip()
        (tmp / "set.json").write_text(json.dumps(clean, ensure_ascii=False, indent=1), encoding="utf-8")
        for name, data in {**found, **docs}.items():          # README/LICENSE carry the set's credits
            (tmp / name).write_bytes(data)
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    return key


def installed_from(files: dict[str, bytes]) -> str | None:
    """Key of the imported set with the same name as ``files``' set.json, if any."""
    try:
        manifest = read_manifest(next((v for k, v in files.items() if k.lower() == "set.json"), None))
    except SetError:
        return None
    key = USER_PREFIX + slug(manifest["name"])
    return key if _folder(key).is_dir() else None


def _same(files: dict[str, bytes], key: str) -> bool:
    folder = _folder(key)
    keep = lambda n: n.endswith(".mp3") or n.lower() in DOCS or n == "set.json"     # noqa: E731
    now = {p.name: p.read_bytes() for p in folder.iterdir() if p.is_file() and keep(p.name)}
    try:
        incoming = json.loads(next(v for k, v in files.items() if k.lower() == "set.json"))
        stored = json.loads(now.pop("set.json", b"{}"))
    except (ValueError, StopIteration):
        return False
    meta = lambda d: {k: str(d.get(k, "")).strip() for k in ("name", "author", "credits")}     # noqa: E731
    return meta(incoming) == meta(stored) and now == {k: v for k, v in files.items() if keep(k) and k != "set.json"}


def pending_imports() -> list[dict]:
    """Sets in the sets folder that are not imported yet, or changed since: ``{"path", "name", "status"
    ("new", "updated" or "invalid"), "tones", "problems", "key"}``. Folders without set.json are skipped."""
    folder = inbox_dir()
    if not folder.is_dir():
        return []
    out = []
    root = folder.resolve()
    for path in sorted(p for p in folder.iterdir() if not p.is_symlink() and p.is_dir()
                       and (p / "set.json").is_file() and p.resolve().parent == root):
        try:
            files = read_source(path)
        except SetError as exc:
            out.append({"path": path, "name": path.name, "tones": 0, "problems": exc.problems, "key": None,
                        "status": "invalid"})
            continue
        entry = {"path": path, "name": path.name, "tones": 0, "problems": [], "key": installed_from(files)}
        try:
            manifest, found = validate(files)
        except SetError as exc:
            entry.update(status="invalid", problems=exc.problems)
            out.append(entry)
            continue
        entry.update(name=manifest["name"], tones=len(found), credits=manifest.get("credits", ""))
        if entry["key"] is None:
            entry["status"] = "new"
        elif not _same(files, entry["key"]):
            entry["status"] = "updated"
        else:
            continue                                   # already imported as it is
        out.append(entry)
    return out


def guide() -> str:
    """The guide to make sets (also for AI agents), with the example recipe."""
    text = (DIR / "guide.md").read_text(encoding="utf-8")
    example = (DIR / "example-arcade.json").read_text(encoding="utf-8")
    return text.replace("{EXAMPLE}", example.strip()).replace("{SETS_FOLDER}", str(inbox_dir()))


def remove(key: str) -> None:
    if not is_user(key):
        raise ValueError("only imported sets can be removed")
    shutil.rmtree(_folder(key))
