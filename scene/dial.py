"""Draws the clock dial."""
import math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
S = 2048
im = Image.new("RGB", (S, S), (228, 219, 196)); d = ImageDraw.Draw(im); c = S / 2
f = ImageFont.truetype(str(Path(__file__).parent / "assets/OldStandard-Regular.ttf"), 250)
for m in range(60):
    a = math.radians(m * 6); r0, r1, w = (870, 960, 22) if m % 5 == 0 else (915, 960, 8)
    d.line([(c + math.sin(a) * r, c - math.cos(a) * r) for r in (r0, r1)], fill=(28, 25, 24), width=w)
d.ellipse((c - 962, c - 962, c + 962, c + 962), outline=(28, 25, 24), width=8)
for h in range(1, 13):
    a = math.radians(h * 30)
    d.text((c + math.sin(a) * 730, c - math.cos(a) * 730), str(h), font=f, fill=(28, 25, 24), anchor="mm")
im.save(sys.argv[1])
