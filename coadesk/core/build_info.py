"""Version and build metadata.

The version comes from ``coadesk.__version__``. CI stamps the build number,
commit and date into the Docker image as environment variables (and into
``coadesk/BUILD.json`` for wheel builds), so every running instance can say
exactly which build it is.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from coadesk import __version__

BUILD_FILE = Path(__file__).resolve().parent.parent / "BUILD.json"


@dataclass(frozen=True)
class BuildInfo:
    version: str
    build: str
    commit: str
    date: str

    @property
    def short_commit(self) -> str:
        return self.commit[:7] if self.commit else ""

    @property
    def label(self) -> str:
        parts = [f"v{self.version}"]
        if self.build:
            parts.append(f"build {self.build}")
        if self.short_commit:
            parts.append(self.short_commit)
        return " · ".join(parts)

    def as_dict(self) -> dict[str, str]:
        return asdict(self)


@lru_cache(maxsize=1)
def get_build_info() -> BuildInfo:
    data: dict[str, str] = {}
    if BUILD_FILE.exists():
        try:
            data = json.loads(BUILD_FILE.read_text())
        except (OSError, ValueError):
            data = {}
    return BuildInfo(
        version=__version__,
        build=os.environ.get("COADESK_BUILD_NUMBER") or str(data.get("build", "")),
        commit=os.environ.get("COADESK_GIT_SHA") or str(data.get("commit", "")),
        date=os.environ.get("COADESK_BUILD_DATE") or str(data.get("date", "")),
    )
