"""The Next.js lockfile must be readable and agree with package.json.

Merging two Dependabot branches once kept both sides of a conflict, leaving two
`specifier` lines for one package. pnpm then refused the whole file, so the
weekly security audit could not run.
"""
import json
import re
from pathlib import Path

APP = Path(__file__).parent / "right-here-right-now"
# `key:` or `key: value`, where the key may be quoted and may itself contain colons.
KEY = re.compile(r"^( *)('[^']*'|[^\s'#-].*?):(?: +(.*))?$")


def lockfile_entries():
    """Yield (line number, path of keys, value) for each mapping key in the lockfile."""
    path = []
    lines = (APP / "pnpm-lock.yaml").read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(lines, 1):
        match = KEY.match(line)
        if not match:
            continue
        indent, key, value = match.groups()
        path = [p for p in path if p[0] < len(indent)] + [(len(indent), key.strip("'"))]
        yield number, tuple(k for _, k in path), (value or "").strip("'")


def test_no_duplicate_or_empty_package_entries():
    seen = {}
    snapshots = {}
    for number, path, value in lockfile_entries():
        assert path not in seen, f"line {number} repeats line {seen[path]}: {' > '.join(path)}"
        seen[path] = number
        if path[0] == "snapshots" and len(path) == 2:
            snapshots[path] = value
        elif path[0] == "snapshots" and len(path) == 3:
            snapshots[path[:2]] = "has contents"
    # A half-merged entry leaves a key with nothing under it (a real empty one is `{}`).
    empty = [path[1] for path, value in snapshots.items() if not value]
    assert snapshots and not empty, f"entries with nothing under them: {empty}"


def test_lockfile_matches_package_json():
    package = json.loads((APP / "package.json").read_text(encoding="utf-8"))
    locked = {
        path[2:4]: value
        for _, path, value in lockfile_entries()
        if path[:2] == ("importers", ".") and path[4:] == ("specifier",)
    }
    wanted = {
        (group, name): version
        for group in ("dependencies", "devDependencies")
        for name, version in package[group].items()
    }
    assert locked == wanted
