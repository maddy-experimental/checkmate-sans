"""Puts PNG pictures into a font as glyphs (CBDT/CBLC, the tables colour emoji use).

Limits of the format: one picture is at most 255 x 255 px, and it can only sit
-128..127 px from the pen. So big pictures are cut into tiles, and the kerning
table (GPOS) carries every glyph to its place.
"""
import struct
from fontTools.ttLib import newTable

PPEM = 255  # the biggest the format allows. One em is 255 picture pixels.


def add_pictures(font, pictures):
    """pictures: {glyph name: (png bytes, width, height)}. Pictures hang down from the pen: top left at (0, 0)."""
    order = {n: i for i, n in enumerate(font.getGlyphOrder())}
    items = sorted((order[n], *p) for n, p in pictures.items())
    data = bytearray(struct.pack(">HH", 3, 0))
    runs = []  # consecutive glyph ids share one index subtable
    for gid, png, w, h in items:
        assert w <= 255 and h <= 255, (gid, w, h)
        if not runs or runs[-1][0] + len(runs[-1][1]) != gid:
            runs.append((gid, [], len(data)))
        runs[-1][1].append(len(data) - runs[-1][2])
        data += struct.pack(">BBbbB", h, w, 0, 0, 0) + struct.pack(">I", len(png)) + png
        runs[-1] = (*runs[-1][:3], len(data) - runs[-1][2])
    array, tables = bytearray(), bytearray()
    for first, offs, start, end in runs:
        array += struct.pack(">HHI", first, first + len(offs) - 1, 8 * len(runs) + len(tables))
        tables += struct.pack(">HHI", 1, 17, start) + struct.pack(f">{len(offs) + 1}I", *offs, end)
    line = struct.pack(">bbBbbbbbbbbb", 127, -128, 255, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    size = struct.pack(">IIII", 8 + 48, len(array) + len(tables), len(runs), 0) + line + line
    size += struct.pack(">HHBBBb", items[0][0], items[-1][0], PPEM, PPEM, 32, 1)
    for tag, blob in ("CBLC", struct.pack(">HHI", 3, 0, 1) + size + array + tables), ("CBDT", bytes(data)):
        t = newTable(tag)
        t = font[tag] = __import__("fontTools.ttLib.tables.DefaultTable", fromlist=["x"]).DefaultTable(tag)
        t.data = bytes(blob)


def add_pictures_mac(font, pictures):
    """The same pictures in sbix, the table Apple's text system reads. It wants a box in glyf too, or it gives a glyph no size."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib.tables.sbixGlyph import Glyph
    from fontTools.ttLib.tables.sbixStrike import Strike
    strike = Strike(ppem=PPEM, resolution=72)
    for n, (png, w, h) in pictures.items():
        pen = TTGlyphPen(None)          # two points: a box with nothing to draw in it
        pen.moveTo((0, -h)); pen.lineTo((w, 0)); pen.closePath()
        font["glyf"][n] = pen.glyph()
        font["hmtx"][n] = (1, 0)        # Chrome, and so Word on the web, skips a picture that is zero wide
        strike.glyphs[n] = Glyph(glyphName=n, graphicType="png ", imageData=png, originOffsetX=0, originOffsetY=0)
    t = font["sbix"] = newTable("sbix")
    t.version, t.flags, t.strikes = 1, 1, {PPEM: strike}
