"""Prints the score sheet: paper, rules and numbers. Also says where each move is written.

python scene/sheet.py OUT.jpg [continued]    a continuation page has no move numbers, so it fits any part of a long game
"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

HERE = Path(__file__).parent
W, H = 3600, 2700                 # 0.36 m x 0.27 m of paper, 10 px per mm
ROWS, BLOCKS = 12, 2
LEFT, TOP, ROW, NUM, CELL = 150, 560, 158, 190, 710
INK = (52, 46, 44)


def cells():
    """Ply number -> (x, baseline y) in sheet pixels, for one page."""
    out = []
    for i in range(ROWS * BLOCKS * 2):
        block, row, col = i // (ROWS * 2), i // 2 % ROWS, i % 2
        x = LEFT + block * (NUM + 2 * CELL + 60) + NUM + col * CELL
        out.append((x, TOP + row * ROW + ROW))
    return out


RESULT = (3090, 325)               # where "1-0" goes


def face(style, size):
    return ImageFont.truetype(str(HERE / f"assets/OldStandard-{style}.ttf"), size)


def main(out, continued=False):
    rng = np.random.default_rng(7)
    # paper: fibres at three sizes over an aged off-white
    base = np.zeros((H, W), np.float32)
    for size, gain in ((3, 5), (24, 4), (400, 9)):
        n = Image.fromarray((rng.random((H // size + 2, W // size + 2)) * 255).astype("uint8"))
        n = np.asarray(n.resize((W, H), Image.BICUBIC), np.float32) / 255 - .5
        base += n * gain
    paper = np.stack([227 + base, 217 + base * 1.05, 193 + base * 1.2], -1)
    ink = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(ink)
    d.text((W // 2, 150), "CONTINUED" if continued else "SCORE OF THE GAME", font=face("Bold", 128), fill=255, anchor="mm")
    small = face("Regular", 78)
    for x0, x1, y, label in ((150, 1390, 330, "White"), (1480, 2720, 330, "Black"), (2810, 3450, 330, "Result")):
        d.text((x0, y), label, font=small, fill=255, anchor="ls")
        d.line((x0 + d.textlength(label, small) + 30, y + 6, x1, y + 6), fill=210, width=4)
    for b in range(BLOCKS):
        x0 = LEFT + b * (NUM + 2 * CELL + 60)
        xs = [x0, x0 + NUM, x0 + NUM + CELL, x0 + NUM + 2 * CELL]
        for c, name in enumerate(("White", "Black")):
            d.text((xs[c + 1] + CELL // 2, TOP - 30), name, font=face("Italic", 74), fill=235, anchor="ms")
        for r in range(ROWS + 1):
            y = TOP + r * ROW
            d.line((xs[0], y, xs[3], y), fill=255 if r in (0, ROWS) else 150, width=9 if r in (0, ROWS) else 4)
        for i, x in enumerate(xs):
            d.line((x, TOP, x, TOP + ROWS * ROW), fill=255 if i in (0, 3) else 190, width=8 if i in (0, 3) else 5)
        for r in range(0 if continued else ROWS):
            d.text((xs[1] - 34, TOP + r * ROW + 112), str(b * ROWS + r + 1), font=small, fill=240, anchor="rs")
    # letterpress is never even
    wear = Image.fromarray((rng.random((H // 6, W // 6)) * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
    a = np.asarray(ink.filter(ImageFilter.GaussianBlur(1.3)), np.float32) / 255
    a = np.clip(a * (.72 + .5 * np.asarray(wear, np.float32) / 255), 0, .93)[..., None]
    im = paper * (1 - a) + np.array(INK) * a
    Image.fromarray(np.clip(im, 0, 255).astype("uint8")).save(out, quality=95)
    print(json.dumps({"size": [W, H], "cells": cells()[:3]}))


if __name__ == "__main__":
    main(sys.argv[1], "continued" in sys.argv)
