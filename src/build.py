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


def pictured():
    import json, zipfile
    from bitmaps import add_pictures
    from placing import place
    z = zipfile.ZipFile(ROOT / "pictures.zip")
    index, squares = json.loads(z.read("index.json")), json.loads(z.read("squares.json"))
    back, sides = [[n for n in index if n.startswith(k)] for k in ("back.", "side.")]
    paper = [n for n in back if index[n][3] >= 1322 - 3]
    R = build(back, sides, [f"sheet.{n}" for n in paper])
    for n in paper:
        index[f"sheet.{n}"] = index[n]
    fb = skeleton(R)
    frames = place(R, index, squares)
    # "calt" is on unless someone turns it off. The page does that while a piece is in the air, so a mated king waits for the blow.
    landing = set(R.after_landing)
    R.top["GSUB"] = [i for i in R.top["GSUB"] if i not in landing]
    R.compile_into(fb.font, extra={"GSUB": [("ss01", R.wide), ("calt", R.after_landing)], "GPOS": list(frames.items())})
    known = set(R.order)
    add_pictures(fb.font, {n: (z.read(n.replace("sheet.", "") + ".png"), *index[n][:2]) for n in index if n in known})
    print(len([n for n in known if ("@" in n or ".aside." in n) and not n.startswith("fall") and n not in index and "." not in n[:2]]), "pictures still missing")
    return R, fb


if __name__ == "__main__":
    t = time.time()
    if "--plain" in sys.argv:
        R = build(["back.0"], ["side.0"], ["sheet.0"])
        fb = skeleton(R)
        R.compile_into(fb.font)
        out = ROOT / "test/plain.ttf"
    else:
        R, fb = pictured()
        out = ROOT / "web/CheckmateSans.ttf"
    fb.save(out)
    if "--names" in sys.argv:           # glyph names for looking inside the pictured font
        (ROOT / "test/names.txt").write_text("\n".join(R.order))
    print(f"{len(R.order)} glyphs, {len(R.gsub)} + {len(R.gpos)} rules, {out.stat().st_size / 1e6:.1f} MB, {time.time() - t:.0f} s")
