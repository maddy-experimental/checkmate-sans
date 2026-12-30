"""Builds the font. `python src/build.py --plain` makes one without pictures, for the chess tests."""
import sys, time
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib.tables._g_l_y_f import Glyph
from shaping import build

ROOT = Path(__file__).parent.parent
EM = 255                                  # one em is 255 picture pixels
WIDTH, HEIGHT = 1080, 1920


def skeleton(R):
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(R.order)
    fb.setupCharacterMap({ord(c): g for c, g in R.keys.items()})
    empty = Glyph()
    fb.setupGlyf({n: empty for n in R.order}, calcGlyphBounds=True)
    fb.setupHorizontalMetrics({n: (0, 0) for n in R.order})
    fb.setupHorizontalHeader(ascent=0, descent=-HEIGHT)
    fb.setupNameTable({"familyName": "Checkmate Sans", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=0, sTypoDescender=-HEIGHT, usWinAscent=0, usWinDescent=HEIGHT, sTypoLineGap=0)
    fb.setupPost(keepGlyphNames="--plain" in sys.argv)
    return fb


if __name__ == "__main__":
    t = time.time()
    if "--plain" in sys.argv:
        R = build(["back.0"], ["side.0"], ["sheet.0"])
        fb = skeleton(R)
        R.compile_into(fb.font)
        out = ROOT / "test/plain.ttf"
    fb.save(out)
    print(f"{len(R.order)} glyphs, {len(R.gsub)} rules, {out.stat().st_size / 1e6:.1f} MB, {time.time() - t:.0f} s")
