"""Tile page/slide images into 2x2 contact sheets for quick visual review.

    .venv\\Scripts\\python scripts\\contact_sheets.py <imageDir> <outDir> <prefix>
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

src, out, prefix = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
out.mkdir(parents=True, exist_ok=True)
files = sorted(p for p in src.glob("*.png") if p.name.startswith(prefix))
CELL_W = 980
for n in range(0, len(files), 4):
    group = files[n:n + 4]
    imgs = [Image.open(f).convert("RGB") for f in group]
    scale = [CELL_W / im.width for im in imgs]
    cells = [im.resize((CELL_W, int(im.height * s))) for im, s in zip(imgs, scale)]
    cell_h = max(c.height for c in cells) + 30
    sheet = Image.new("RGB", (CELL_W * 2 + 30, cell_h * 2 + 10), (120, 120, 130))
    d = ImageDraw.Draw(sheet)
    for i, (c, f) in enumerate(zip(cells, group)):
        x, y = 10 + (i % 2) * (CELL_W + 10), 10 + (i // 2) * cell_h
        sheet.paste(c, (x, y + 22))
        d.text((x, y + 4), f.name, fill=(255, 255, 0))
    sheet.save(out / f"{prefix}sheet_{n // 4 + 1:02d}.png")
print(f"{len(files)} images -> {(len(files) + 3) // 4} sheets")
