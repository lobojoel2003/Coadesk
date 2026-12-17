"""Shrink README screenshots: 256-colour palette without dithering keeps UI text crisp.

python scripts/optimize_images.py docs/images/*.png
"""

import sys
from pathlib import Path

from PIL import Image


def optimize(path: Path) -> tuple[int, int]:
    before = path.stat().st_size
    image = Image.open(path).convert("RGB")
    image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
        path, optimize=True
    )
    return before, path.stat().st_size


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        before, after = optimize(Path(arg))
        print(f"{arg}: {before // 1024} KB -> {after // 1024} KB")
