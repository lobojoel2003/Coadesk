"""Render the demo drawings in ``demo_art.py`` to PNG.

Development-only helper. Needs Node.js with Playwright and Chromium:

    python scripts/render_demo_art.py

Writes PNGs to ``coadesk/core/demo/figures`` and ``coadesk/core/demo/facades``.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import demo_art

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "coadesk" / "core" / "demo"


def main() -> None:
    jobs = []
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        drawings = [(DEMO / "figures" / f"{n}.png", b()) for n, b in demo_art.FIGURES.items()]
        drawings += [(DEMO / "facades" / f"{s}.png", demo_art.facade(s)) for s in demo_art.FACADES]
        for index, (target, markup) in enumerate(drawings):
            source = tmpdir / f"{index}.svg"
            source.write_text(markup)
            target.parent.mkdir(parents=True, exist_ok=True)
            jobs.append({"svg": str(source), "png": str(target)})
        manifest = tmpdir / "jobs.json"
        manifest.write_text(json.dumps({"width": demo_art.W, "height": demo_art.H, "jobs": jobs}))
        subprocess.run(["node", str(ROOT / "scripts" / "rasterize.js"), str(manifest)], check=True)


if __name__ == "__main__":
    main()
