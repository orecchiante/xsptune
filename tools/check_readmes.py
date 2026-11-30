#!/usr/bin/env python3
"""Check the README and its translations (``docs/readme/README.<code>.md``).

* every relative link and image (Markdown or ``<img src>``) points to an existing file;
* every ``#anchor`` matches a heading of its target, with GitHub's rules (lower case, punctuation removed,
  spaces as hyphens; letters, marks and digits of every script are kept);
* every language in ``LANGUAGES`` has a README, and each one carries the same language bar.

    python tools/check_readmes.py            # exit code 1 and a list of problems if anything is wrong

Standard library only.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = ["en", "zh", "hi", "es", "ar", "fr", "bn", "pt", "ru", "id"]   # same order as the app
LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(([^)\s]+)\)")
SRC = re.compile(r"<img[^>]*\ssrc=\"([^\"]+)\"")
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.M)
FENCE = re.compile(r"^```.*?^```", re.M | re.S)


def readme(code: str) -> Path:
    return ROOT / "README.md" if code == "en" else ROOT / "docs" / "readme" / f"README.{code}.md"


def slug(heading: str) -> str:
    heading = re.sub(r"[*_`]", "", heading).strip().lower()
    kept = "".join(c for c in heading if c in " -" or unicodedata.category(c)[0] in "LMN")
    return kept.replace(" ", "-")


def anchors(text: str) -> set[str]:
    seen: dict[str, int] = {}
    out = set()
    for h in HEADING.findall(FENCE.sub("", text)):
        s = slug(h)
        n = seen.get(s, 0)
        out.add(s if n == 0 else f"{s}-{n}")
        seen[s] = n + 1
    return out


def check(path: Path) -> list[str]:
    problems = []
    text = path.read_text(encoding="utf-8")
    body = FENCE.sub("", text)
    for target in LINK.findall(body) + SRC.findall(body):
        if re.match(r"[a-z]+:", target):
            continue
        file, _, frag = target.partition("#")
        dest = (path.parent / file).resolve() if file else path
        if file and not dest.exists():
            problems.append(f"{path.relative_to(ROOT)}: missing file {target}")
            continue
        if frag and dest.suffix == ".md" and frag not in anchors(dest.read_text(encoding="utf-8")):
            problems.append(f"{path.relative_to(ROOT)}: no heading for #{frag} in {dest.relative_to(ROOT)}")
    return problems


def main() -> int:
    problems = []
    bars = {}
    for code in LANGUAGES:
        path = readme(code)
        if not path.exists():
            problems.append(f"missing translation: {path.relative_to(ROOT)}")
            continue
        problems += check(path)
        bar = next((line for line in path.read_text(encoding="utf-8").splitlines() if " · " in line
                    and "README" in line), "")
        names = re.sub(r"\]\([^)]*\)|[\[\]*]", "", bar)
        bars[code] = names
    if len(set(bars.values())) > 1:
        problems.append("the language bars differ between READMEs: " + "; ".join(f"{k}: {v}" for k, v in bars.items()))
    for p in problems:
        print(p)
    print(f"{len(bars)} READMEs checked, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
