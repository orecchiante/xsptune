#!/usr/bin/env python3
"""List or check translatable strings (calls to ``_("...")``) in src/xsptune.

    python tools/i18n_extract.py              # print the strings as a JSON template
    python tools/i18n_extract.py --check      # fail on obsolete keys; missing translations are only reported
    python tools/i18n_extract.py --strict     # fail on missing translations too (before a release)
    python tools/i18n_extract.py --update     # add missing keys (empty) and drop obsolete ones
"""
import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1] / "src" / "xsptune"


def strings() -> list[str]:
    found = set()
    for path in ROOT.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_" \
                    and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                found.add(node.args[0].value)
    return sorted(found)


def catalogs():
    return sorted((ROOT / "locales").glob("*.json"))


def main() -> int:
    keys = strings()
    strict = "--strict" in sys.argv
    if "--check" in sys.argv or "--update" in sys.argv or strict:
        bad = 0
        for cat in catalogs():
            data = json.loads(cat.read_text(encoding="utf-8"))
            missing = [k for k in keys if not data.get(k)]
            obsolete = [k for k in data if k not in keys]
            if "--update" in sys.argv:
                data = {k: data.get(k, "") for k in keys}
                cat.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"{cat.name}: {len(keys) - len(missing)}/{len(keys)} translated, {len(obsolete)} obsolete")
            bad += len(obsolete) + (len(missing) if strict else 0)
        return 1 if bad and ("--check" in sys.argv or strict) else 0
    print(json.dumps({k: "" for k in keys}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
