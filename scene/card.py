"""Prints the card that says what this is, and turns its photograph into a see-through picture for the page.

python scene/card.py print OUT.jpg                          paper and words, like the score sheet
blender -b scene.blend -P scene/card_photo.py -- OUT.jpg DIR   lays it on the table and photographs it
python scene/card.py cut DIR web/card.webp                  the card and its shadow, without the table
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np

HERE = Path(__file__).parent
W, H = 3000, 2940                 # 0.36 m x 0.353 m of paper
SIDE, INK = 170, (24, 20, 18)
TITLE = "WHAT IS THIS?"
WORDS = ["This is a font. The board, the pieces, the handwriting and the rules of chess are all inside one font file. All you see, apart from this card, is a line of text.",
         "Type a move, like e4. The font plays it, or crosses it out if it isn’t allowed."]
LINK = "How it works"


def face(style, size):
    return ImageFont.truetype(str(HERE / f"assets/OldStandard-{style}.ttf"), size)


def lines(d, text, font):
    out = [""]
    for word in text.split():
        longer = (out[-1] + " " + word).strip()
        if d.textlength(longer, font) > W - 2 * SIDE:
            out.append(word)
        else:
            out[-1] = longer
    return out


def printed(out):
    rng = np.random.default_rng(11)
    base = np.zeros((H, W), np.float32)             # the same paper as the score sheet
    for size, gain in ((3, 5), (24, 4), (400, 9)):
        n = Image.fromarray((rng.random((H // size + 2, W // size + 2)) * 255).astype("uint8"))
        base += (np.asarray(n.resize((W, H), Image.BICUBIC), np.float32) / 255 - .5) * gain
    paper = np.stack([227 + base, 217 + base * 1.05, 193 + base * 1.2], -1)
    ink = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(ink)
    d.text((W // 2, 250), TITLE, font=face("Bold", 212), fill=255, anchor="mm")
    d.line((SIDE, 420, W - SIDE, 420), fill=255, width=9)
    d.line((SIDE, 442, W - SIDE, 442), fill=190, width=4)
    body, y = face("Regular", 192), 660
    for text in WORDS:
        for line in lines(d, text, body):
            d.text((SIDE, y), line, font=body, fill=255, anchor="ls", stroke_width=2)
            y += 238
        y += 84
    d.text((SIDE, y), LINK, font=body, fill=255, anchor="ls", stroke_width=2)
    end = SIDE + d.textlength(LINK, body)
    d.line((SIDE, y + 34, end, y + 34), fill=235, width=9)
    assert y + 60 < H - 100, f"the words end at {y}"
    wear = Image.fromarray((rng.random((H // 6, W // 6)) * 255).astype("uint8")).resize((W, H), Image.BICUBIC)
    a = np.asarray(ink.filter(ImageFilter.GaussianBlur(1.3)), np.float32) / 255
    a = np.clip(a * (.88 + .3 * np.asarray(wear, np.float32) / 255), 0, .97)[..., None]
    Image.fromarray(np.clip(paper * (1 - a) + np.array(INK) * a, 0, 255).astype("uint8")).save(out, quality=95)
    Path(out).with_suffix(".json").write_text(json.dumps({"size": [W, H], "link": [SIDE - 40, y - 190, end + 40, y + 80]}))
    print("last line at", y, "of", H)


def cut(folder, out):
    """Inside the outline, the photograph. Outside it, however much darker the card makes the table."""
    folder = Path(folder)
    read = lambda n: np.asarray(Image.open(folder / n).convert("RGB"), np.float32) / 255
    card, bare, cover = read("with.png"), read("without.png"), read("cover.png")[..., :1]
    blur = lambda a, r: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255
    out_of = 1 - cover
    light = lambda im: (im.mean(-1) * out_of[..., 0])
    shade = 1 - (blur(light(card), 4) + .002) / (blur(light(bare), 4) + .002)
    shade = np.clip((shade - .1) / .9, 0, 1)
    h, w = shade.shape                              # nothing may be left at the edge of the picture
    edge = np.minimum.reduce([np.arange(w)[None].repeat(h, 0), w - 1 - np.arange(w)[None].repeat(h, 0), np.arange(h)[:, None].repeat(w, 1), h - 1 - np.arange(h)[:, None].repeat(w, 1)])
    shade = (shade * np.clip(edge / 14, 0, 1))[..., None]
    alpha = cover + (1 - cover) * shade
    solid = np.where(cover > .02, card, 0)
    colour = np.where(alpha > 0, solid * cover / np.maximum(alpha, 1e-4), 0)
    Image.fromarray((np.clip(np.concatenate([colour, alpha], -1), 0, 1) * 255 + .5).astype("uint8"), "RGBA").save(out, quality=90, method=6)
    print(out, (w, h), Path(out).stat().st_size, "bytes")


if __name__ == "__main__":
    {"print": printed, "cut": cut}[sys.argv[1]](*sys.argv[2:])
