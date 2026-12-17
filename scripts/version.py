"""Release helper used by CI. Reads the version without importing Django.

    python scripts/version.py            print the version, e.g. 1.0.0
    python scripts/version.py --stamp    write coadesk/BUILD.json (build number, commit, date)
    python scripts/version.py --notes    print this version's CHANGELOG section (fails if missing)

The build number is the number of commits reachable from HEAD, so CI and
release builds of the same commit always get the same number.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def version() -> str:
    text = (ROOT / "coadesk" / "__init__.py").read_text()
    match = re.search(r'^__version__ = "([^"]+)"', text, re.MULTILINE)
    if not match:
        sys.exit("coadesk/__init__.py has no __version__")
    return match.group(1)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def stamp() -> dict:
    info = {
        "version": version(),
        "build": git("rev-list", "--count", "HEAD"),
        "commit": git("rev-parse", "HEAD"),
        "date": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    (ROOT / "coadesk" / "BUILD.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


def notes(ver: str) -> str:
    changelog = (ROOT / "CHANGELOG.md").read_text()
    pattern = rf"^## \[{re.escape(ver)}\][^\n]*\n(.*?)(?=^## \[|\Z)"
    match = re.search(pattern, changelog, re.MULTILINE | re.DOTALL)
    if not match or not match.group(1).strip():
        sys.exit(f"CHANGELOG.md has no section for {ver}")
    return match.group(1).strip() + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stamp", action="store_true")
    group.add_argument("--notes", action="store_true")
    args = parser.parse_args()
    if args.stamp:
        print(json.dumps(stamp()))
    elif args.notes:
        sys.stdout.write(notes(version()))
    else:
        print(version())


if __name__ == "__main__":
    main()
