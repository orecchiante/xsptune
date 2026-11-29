"""Check tracked and packaged files for local research data, personal paths and common credential formats.

    python .github/check_public_files.py --tracked [--private LIST] [dist/*.tar.gz dist/*.whl]

``--private LIST`` names a local, never-committed file with one literal string per line (for example your
chip key, Bluetooth address or user name) that must not appear in any checked file, text or binary."""

import argparse
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

PRIVATE_DIRECTORIES = {
    ".git", ".venv", ".xsptune", "auditoria", "evidencia", "recursos", "referencias",
    "respaldos", "revision-ui", "scripts-previos", "sonidos-prototipo",
}
PRIVATE_SUFFIXES = {".bin", ".dump", ".key", ".partial", ".pem", ".pfx", ".p12", ".wtg", ".wts"}
TEXT_SUFFIXES = {".ini", ".json", ".md", ".py", ".sh", ".toml", ".txt", ".yaml", ".yml"}
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"
    rb"|github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,}"
    rb"|AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}|sk-(?:proj|svcacct)-[A-Za-z0-9_-]{20,}",
)
BUILTIN_SETS = {"classic", "crystal", "minimal", "soft"}
HOME_PATH = re.compile(rb"(?:/Users|/home)/(?!runner\b)[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\[A-Za-z0-9._-]+")
MAC = re.compile(rb"(?<![0-9A-Fa-f:])(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:])")
PRIVATE: list[bytes] = []


def path_problem(name):
    path = PurePosixPath(name)
    parts = tuple(part.lower() for part in path.parts)
    if path.is_absolute() or ".." in parts or "\\" in name:
        return "unexpected archive path"
    if PRIVATE_DIRECTORIES.intersection(parts) or path.suffix.lower() in PRIVATE_SUFFIXES:
        return "local data, manufacturer firmware or signing material"
    if parts and (parts[-1] in {".env", ".ds_store", "id_ed25519", "id_rsa"}
                  or parts[-1].startswith(".env.") and parts[-1] != ".env.example"):
        return "local configuration or credentials"
    if path.suffix.lower() in {".mp3", ".wav", ".flac", ".ogg"} and not (
        path.suffix == ".mp3"
        and path.parent.name in BUILTIN_SETS
        and path.parent.parent.parts[-2:] == ("xsptune", "tonesets")
    ):
        return "audio outside the generated tone sets"
    return None


def check(name, read):
    problem = path_problem(name)
    if problem is None:
        data = read()
        if PurePosixPath(name).suffix.lower() in TEXT_SUFFIXES:
            if SECRET.search(data):
                problem = "credential pattern"
            elif HOME_PATH.search(data):
                problem = "personal folder path"
            elif MAC.search(data):
                problem = "hardware (MAC) address"
        if problem is None and any(word.lower() in data.lower() for word in PRIVATE):
            problem = "string from the --private list"
    if problem:
        print(f"{name!r}: {problem}")
        return False
    return True


def check_tracked():
    found = subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0")
    ok = True
    for raw_name in filter(None, found):
        name = raw_name.decode("utf-8", errors="surrogateescape")
        path = Path(name)
        if not path.is_file() or path.is_symlink():
            print(f"{name!r}: expected a regular file")
            ok = False
        elif not check(name, path.read_bytes):
            ok = False
    return ok


def check_archive(path):
    ok = True
    if path.suffix in (".whl", ".zip"):              # wheels and the launcher zips
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                if not check(member.filename, lambda: archive.read(member)):
                    ok = False
    else:
        with tarfile.open(path, "r:gz") as archive:
            for member in archive:
                if not (member.isfile() or member.isdir()):
                    print(f"{member.name!r}: expected a regular file or directory")
                    ok = False
                elif not check(member.name, (lambda: b"") if member.isdir() else
                               (lambda: archive.extractfile(member).read())):
                    ok = False
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracked", action="store_true")
    parser.add_argument("--private", type=Path, help="local file of literal strings that must not appear")
    parser.add_argument("archives", type=Path, nargs="*")
    args = parser.parse_args()
    if args.private:
        PRIVATE.extend(line.strip().encode() for line in args.private.read_text().splitlines() if line.strip())
    if not args.tracked and not args.archives:
        parser.error("specify --tracked, an archive, or both")
    results = [check_tracked()] if args.tracked else []
    results.extend(check_archive(path) for path in args.archives)
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
