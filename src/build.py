"""Builds the font. `--plain` makes one without pictures, for the chess tests. `--mac` makes one for Mac apps such as TextEdit."""
import sys, time
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib.tables._g_l_y_f import Glyph
from shaping import build

ROOT = Path(__file__).parent.parent
EM = 255                                  # one em is 255 picture pixels
WIDTH, HEIGHT = 1080, 1920
MAC = "--mac" in sys.argv
NAME = "Checkmate Sans Mac" if MAC else "Checkmate Sans"
VERSION = "1.2" if MAC else "1.1"


def skeleton(R):
    fb = FontBuilder(EM, isTTF=True)
    fb.setupGlyphOrder(R.order)
    keys = dict(R.keys)
    if MAC:     # Word makes the first letter of a line a capital. B stays the bishop.
        keys |= {c.upper(): keys[c] for c in "acdefgh"}
    fb.setupCharacterMap({ord(c): g for c, g in keys.items()})
    empty = Glyph()
    fb.setupGlyf({n: empty for n in R.order}, calcGlyphBounds=True)
    fb.setupHorizontalMetrics({n: (0, 0) for n in R.order})
    fb.setupHorizontalHeader(ascent=0, descent=-HEIGHT)
    fb.setupNameTable({"familyName": NAME, "styleName": "Regular", "uniqueFontIdentifier": NAME + " " + VERSION, "fullName": NAME, "version": "Version " + VERSION, "psName": NAME.replace(" ", "") + "-Regular"})
    fb.setupOS2(sTypoAscender=0, sTypoDescender=-HEIGHT, usWinAscent=0, usWinDescent=HEIGHT, sTypoLineGap=0)
    fb.setupPost(keepGlyphNames="--plain" in sys.argv)
    return fb


def pictured():
    import json, zipfile
    from bitmaps import add_pictures, add_pictures_mac
    from placing import place
    z = zipfile.ZipFile(ROOT / "pictures.zip")
    index, squares = json.loads(z.read("index.json")), json.loads(z.read("squares.json"))
    R = build(*[[n for n in index if n.startswith(k)] for k in ("back.", "side.", "sheet.")], lone_space=not MAC)      # Word ends every line with a space of its own, which drew a second board
    fb = skeleton(R)
    if MAC:     # TextEdit cuts a line off at its width, so the first glyph is as wide as the board and every picture steps back over it
        index = {n: [*p[:2], p[2] - WIDTH, *p[3:]] for n, p in index.items()}
        fb.font["hmtx"]["start"] = (WIDTH, 0)
    frames = place(R, index, squares)
    features = [("ss01", R.wide)]
    if not MAC:     # "calt" is on unless someone turns it off. The page does that while a piece is in the air, so a mated king waits for the blow. Word turns it off for good, so the Mac font does without.
        landing = set(R.after_landing)
        R.top["GSUB"] = [i for i in R.top["GSUB"] if i not in landing]
        features.append(("calt", R.after_landing))
    R.compile_into(fb.font, extra={"GSUB": features, "GPOS": list(frames.items())})
    known = set(R.order)
    (add_pictures_mac if MAC else add_pictures)(fb.font, {n: (z.read(n + ".png"), *index[n][:2]) for n in index if n in known})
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
        out = ROOT / ("web/CheckmateSansMac.ttf" if MAC else "web/CheckmateSans.ttf")
    fb.save(out)
    if "--names" in sys.argv:           # glyph names for looking inside the pictured font
        (ROOT / "test/names.txt").write_text("\n".join(R.order))
    print(f"{len(R.order)} glyphs, {len(R.gsub)} + {len(R.gpos)} rules, {out.stat().st_size / 1e6:.1f} MB, {time.time() - t:.0f} s")
