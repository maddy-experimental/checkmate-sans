"""Turns the raw renders into see-through pictures, writes the handwriting, and packs it all in pictures.zip.

python src/pictures.py RAW_FOLDER
"""
import io, json, math, random, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2, imagequant, numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scene"))
import sheet as paper
W, H, LIMIT = 1080, 1920, 254
CUTS_Y = [0, 220, 441, 661, 882, 1102, 1322, 1522, 1722, 1920]
SIDE = 1168                          # how much further the table goes on either side
RAW = Path(sys.argv[1]) if len(sys.argv) > 1 else None


def load(name):
    im = cv2.imread(str(RAW / f"{name}.png"), cv2.IMREAD_UNCHANGED)
    if im is None:
        return None
    im = im.astype(np.float32) / (65535 if im.dtype == np.uint16 else 255)
    return im[..., 2::-1] if im.ndim == 3 else im             # to RGB, without transparency


def pack(rgb, a, x, y, colours=256):
    """-> (png, w, h, x, y), trimmed to what can be seen"""
    alpha = np.clip(a * 255 + .5, 0, 255).astype(np.uint8)
    ys, xs = np.nonzero(alpha > 3)
    if not len(ys):
        return None
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    out = np.dstack([np.clip(rgb * 255 + .5, 0, 255).astype(np.uint8), alpha])[y0:y1, x0:x1]
    im = imagequant.quantize_pil_image(Image.fromarray(np.ascontiguousarray(out), "RGBA"), dithering_level=.9, max_colors=colours, min_quality=0, max_quality=96)
    b = io.BytesIO(); im.save(b, "PNG", optimize=True)
    return b.getvalue(), int(x1 - x0), int(y1 - y0), int(x + x0), int(y + y0)


def shade(before, after):
    """The least see-through layer that turns `before` into `after`: shadow, reflection and bounced light at once."""
    before = before + np.median(after - before, (0, 1))      # two renders can differ by a hair overall
    d = after - before
    seen = np.abs(d).max(-1)
    a = np.maximum((-d / np.maximum(before, 1e-3)).max(-1), (d / np.maximum(1 - before, 1e-3)).max(-1))
    a = cv2.GaussianBlur(np.clip(a, 0, 1), (0, 0), .8) * np.clip((cv2.GaussianBlur(seen, (0, 0), 2) - .005) / .011, 0, 1)
    colour = (after - before * (1 - a[..., None])) / np.maximum(a, 1e-3)[..., None]
    return np.clip(colour, 0, 1), a


def fade_edges(a, n=14):
    h, w = a.shape
    fx = np.minimum(np.minimum(np.arange(w) + 1, np.arange(w)[::-1] + 1) / n, 1)
    fy = np.minimum(np.minimum(np.arange(h) + 1, np.arange(h)[::-1] + 1) / n, 1)
    return a * np.outer(fy, fx)


def man(job):
    """name of the render, name of its ground -> its shade and itself"""
    name, ground, together, wide, tight = job
    c, b, a, m = load("c_" + ground), load("b_" + name), load("a_" + name), load("m_" + name)
    if any(v is None for v in (a, b, c, m)):
        return name, None, None
    if m.ndim == 3:
        m = m[..., 0]
    m = np.clip((m - m[0, 0] - .01) / (m.max() - m[0, 0] - .02), 0, 1)     # the empty world isn't perfectly black
    sc, sa = shade(c, b)
    sa = fade_edges(sa)
    seen = np.nonzero(sa.max(0) > .03)[0]
    if len(seen):                                        # a glyph is at most 255 pixels wide: long shadows thin out
        sa = sa * np.clip((max(0, seen[0] - 4) + LIMIT - np.arange(sa.shape[1])) / 90, 0, 1)
        sa[:, :max(0, seen[0] - 4)] = 0
        rows = np.nonzero(sa.max(1) > .03)[0]
        top = max(0, rows[0] - 4) if len(rows) else 0
        sa = sa * np.clip((top + LIMIT - np.arange(sa.shape[0])) / 20, 0, 1)[:, None]
        sa[:top] = 0
    y, x = tight[1] - wide[1], tight[0] - wide[0]
    cy, cx = max(0, -y), max(0, -x)                      # a crop can start a pixel or two outside the bigger one
    a, m = a[cy:cy + b.shape[0] - max(y, 0), cx:cx + b.shape[1] - max(x, 0)], m[cy:cy + b.shape[0] - max(y, 0), cx:cx + b.shape[1] - max(x, 0)]
    y, x, tight = max(y, 0), max(x, 0), [tight[0] + cx, tight[1] + cy]
    under = b[y:y + a.shape[0], x:x + a.shape[1]]
    colour = np.where(m[..., None] > .02, (a - under * (1 - m[..., None])) / np.maximum(m, .02)[..., None], 0)
    colour = np.clip(colour, 0, 1)
    if not together:
        # No light reaches the wood right under a man, so it is black. Nobody sees it until he is picked up, and then
        # it looks like a hole. Where he covers it, swap it for the soft kind of shadow a raised man would throw.
        covered = np.zeros_like(sa); covered[y:y + a.shape[0], x:x + a.shape[1]] = m
        # It reaches a little past his base, or the thin dark line where he touches the wood stays behind as a ring.
        disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        covered = cv2.GaussianBlur(cv2.dilate((covered > .95).astype(np.float32), disc), (0, 0), 2.5)
        soft = cv2.GaussianBlur(np.minimum(sa, .86), (0, 0), 4.5)
        sc = sc * (1 - covered[..., None]) + np.array([.075, .038, .013]) * covered[..., None]
        sa = sa * (1 - covered) + soft * covered
        return name, pack(sc, sa, *wide[:2], colours=64), pack(colour, m, *tight[:2], colours=160)
    M = np.zeros_like(sa); K = np.zeros_like(sc)
    M[y:y + a.shape[0], x:x + a.shape[1]] = m; K[y:y + a.shape[0], x:x + a.shape[1]] = colour
    left = max(0, np.nonzero(M.max(0) > .01)[0].min() - 6)
    run = np.clip((left + LIMIT - np.arange(sa.shape[1])) / 40, 0, 1) * (np.arange(sa.shape[1]) >= left)
    sa = sa * run
    out = M + sa * (1 - M)
    rgb = (K * M[..., None] + sc * (sa * (1 - M))[..., None]) / np.maximum(out, 1e-3)[..., None]
    return name, None, pack(rgb, out, *wide[:2])


class Pen:
    """Writes on the curled, tilted paper: follows the projected grid of the sheet."""
    INK = np.array([24, 30, 62]) / 255
    RED = np.array([168, 30, 24]) / 255

    def __init__(self):
        s = json.loads((RAW / "sheet.json").read_text())
        self.grid = np.array(s["grid"], np.float32).reshape(s["ny"] + 1, s["nx"] + 1, 2)
        self.nx, self.ny = s["nx"], s["ny"]
        self.font = ImageFont.truetype(str(ROOT / "scene/assets/NothingYouCouldDo.ttf"), 400)
        self.size = 174 / 400                        # letters are drawn at 400 and written at 174 sheet pixels
        self.noise = cv2.GaussianBlur(np.random.default_rng(3).random((900, 900)).astype(np.float32), (0, 0), 5)
        self.noise = (self.noise - self.noise.min()) / np.ptp(self.noise)

    def at(self, x, y):
        """sheet pixel -> picture pixel"""
        u, v = x / paper.W * self.nx, (1 - y / paper.H) * self.ny
        i, j = int(min(max(u, 0), self.nx - 1e-3)), int(min(max(v, 0), self.ny - 1e-3))
        fu, fv = u - i, v - j
        g = self.grid
        return ((g[j, i] * (1 - fu) + g[j, i + 1] * fu) * (1 - fv) + (g[j + 1, i] * (1 - fu) + g[j + 1, i + 1] * fu) * fv)

    def put(self, mask, x, y, ox, oy, scale, colour, strength=.93, turn=0):
        """mask: big drawing whose point (ox, oy) lands on sheet point (x, y)"""
        p, S = self.at(x, y), 6
        ex, ey = (self.at(x + 60, y) - p) / 60 * scale, (self.at(x, y + 60) - p) / 60 * scale
        c, s = math.cos(turn), math.sin(turn)
        ex, ey = ex * c + ey * s, ey * c - ex * s
        h, w = mask.shape
        corners = np.array([p + ex * (cx - ox) + ey * (cy - oy) for cx in (0, w) for cy in (0, h)])
        x0, y0 = np.floor(corners.min(0)).astype(int) - 2
        x1, y1 = np.ceil(corners.max(0)).astype(int) + 2
        A = np.array([[ex[0], ey[0], p[0] - ex[0] * ox - ey[0] * oy - x0], [ex[1], ey[1], p[1] - ex[1] * ox - ey[1] * oy - y0]]) * S
        big = cv2.warpAffine(mask, A.astype(np.float32), ((x1 - x0) * S, (y1 - y0) * S), flags=cv2.INTER_AREA)
        small = cv2.resize(big, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), .45)
        return pack(np.broadcast_to(colour, (*small.shape, 3)), np.clip(small * strength, 0, 1), x0, y0, colours=48)

    def letter(self, ch, rng):
        box = self.font.getbbox("O-O" if ch == "~" else ch)
        w = int(self.font.getlength(ch if ch != "~" else "m"))
        im = Image.new("L", (w + 240, 700), 0)
        d = ImageDraw.Draw(im)
        if ch == "~":
            pts = [(120 + i * 9, 380 + 55 * math.sin(i * 1.9) + rng.uniform(-14, 14)) for i in range(int(w / 9))]
            d.line(pts, fill=255, width=17, joint="curve")
        else:
            d.text((120, 440), ch, font=self.font, fill=255, anchor="ls", stroke_width=2)
        m = np.asarray(im, np.float32) / 255
        ox, oy = rng.randrange(100), rng.randrange(100)
        n = cv2.resize(self.noise[oy:oy + 350, ox:ox + (w + 240) // 2 + 1], (m.shape[1], m.shape[0]))
        return m * (.80 + .28 * n), w


def handwriting(n):
    pen, out = Pen(), {}
    from shaping import WRITTEN
    x, y = paper.cells()[n]
    base = y - 24
    for ch in WRITTEN:
        rng = random.Random(f"{ch}{n}")
        m, w = pen.letter(ch, rng)
        k = pen.size * rng.uniform(.96, 1.05)
        p = pen.put(m, x + 46, base + rng.uniform(-5, 5), 120, 440, k, pen.INK, turn=rng.uniform(-.035, .035))
        o, e = pen.at(x + 46, base), pen.at(x + 46 + w * pen.size, base)
        out[f"pen.{ch}.{n}"] = (*p, float(e[0] - o[0]), float(e[1] - o[1]))
    rng = random.Random(n)
    im = Image.new("L", (1000, 400), 0); d = ImageDraw.Draw(im)
    for k in range(2):
        a, b = 175 + 45 * k + rng.uniform(-12, 12), 150 + 45 * k + rng.uniform(-12, 12)
        d.line([(60 + t * 22, a + (b - a) * t / 38 + 7 * math.sin(t / 5 + k * 2 + rng.random())) for t in range(39)], fill=255, width=15, joint="curve")
    m = np.asarray(im, np.float32) / 255
    grain = np.random.default_rng(n).random((100, 250)).astype(np.float32)
    m *= np.clip(.35 + cv2.resize(grain, (1000, 400)) * 1.1, 0, 1)
    out[f"strike.{n}"] = pen.put(m, x + 20, base - 45, 60, 200, .50, pen.RED, .95)
    c = [pen.at(px, py) for px in (x + 8, x + paper.CELL - 8) for py in (y - paper.ROW - 24, y + 24)]
    x0, y0, x1, y1 = [int(v) for v in (min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c))]
    out[f"patch.{n}"] = (x0, y0, x1, y1)
    return out


def result(text):
    pen = Pen()
    im = Image.new("L", (1100, 700), 0); d = ImageDraw.Draw(im)
    d.text((120, 440), text, font=pen.font, fill=255, anchor="ls", stroke_width=4)
    x, y = paper.RESULT
    return pen.put(np.asarray(im, np.float32) / 255, x + 60, y - 14, 120, 440, .60, pen.INK)


def tile(a):
    x0, y0, x1, y1, base = a
    crop = base[y0:y1, x0:x1]
    im = imagequant.quantize_pil_image(Image.fromarray(np.dstack([crop, np.full(crop.shape[:2], 255, np.uint8)]), "RGBA"), dithering_level=1, max_colors=256, min_quality=0, max_quality=100)
    b = io.BytesIO(); im.convert("P").save(b, "PNG", optimize=True)
    return b.getvalue(), x1 - x0, y1 - y0, x0 - SIDE, y0


PAPER, EDGE = 1319, 1352                                # rows of tiles with the score sheet in them; where the paper starts


def without_specks(im):
    """The scanned table has a few drops of pale blue paint. In a small picture they look like dead pixels."""
    blue = ((im[..., 2] > im[..., 0] + 6) & (im[..., 2] > 34)).astype(np.uint8)
    n, label, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(blue, np.ones((9, 9), np.uint8)))
    small = np.zeros(n, np.uint8); small[1:] = stats[1:, 4] < 700
    x = 1950 if im.shape[1] > W else 1950 - SIDE
    mask = small[label]; mask[230:530, x:x + 300] = 0               # the cup is painted blue on purpose
    out = np.clip(im, 0, 255).astype(np.uint8)
    return np.where(mask[..., None] > 0, cv2.inpaint(out, mask, 5, cv2.INPAINT_TELEA), im)


def main():
    boxes = json.loads((RAW / "boxes.json").read_text())
    jobs = []
    for name in boxes:
        key, _, where = name.partition("_")
        if len(key) == 2 and key[0] in "wb" and key[1] in "KQRBNP":
            jobs.append((name, where, "near" in where or "far" in where, boxes[where], boxes[name]))
        elif "Kfallen" in name:
            jobs.append((name, name.split("_", 1)[1], True, boxes[name.split("_", 1)[1]], boxes[name]))
    pics, missing = {}, 0
    grain = np.random.default_rng(1).uniform(0, 1, (H, 2 * SIDE + W, 1))
    table, sides, second = (np.clip(load(n), 0, 1) * 255 for n in ("base", "sides", "continued"))
    table, sides, second = without_specks(table), without_specks(sides), without_specks(second)
    base, wide, turned = table + grain, sides + grain, table + grain        # the board; what lies either side; the second sheet
    turned[:, SIDE:SIDE + W] = second + grain[:, SIDE:SIDE + W]
    base, wide, turned = (np.clip(p, 0, 255).astype(np.uint8) for p in (base, wide, turned))
    with ProcessPoolExecutor(6) as ex:
        for name, sh, me in ex.map(man, jobs, chunksize=8):
            if me is None:
                missing += 1; continue
            key, _, where = name.partition("_")
            if "fallen" in key:
                sq, way = where.split("_"); pics[f"{key[:2]}.{way}@{sq}"] = me
            elif where[0] in "nf" and where[-1].isdigit() and len(where) > 2:
                pics[f"{key}.aside.{where.lstrip('nearf')}"] = me
            else:
                pics[f"{key}@{where}"] = me
                if sh: pics[f"shade.{key}@{where}"] = sh
        for part in ex.map(handwriting, range(48)):
            pics.update(part)
        spans, lap = [], 2
        xs = list(range(0, SIDE, 234))[:-1]
        def cut(a, b, n): return [round(a + (b - a) * i / n) for i in range(n + 1)]
        for kind, x0, x1, n in (("side.l", 0, SIDE, 5), ("back", SIDE, SIDE + W, 5), ("side.r", SIDE + W, 2 * SIDE + W, 5)):
            c = cut(x0, x1, n)
            for j in range(len(CUTS_Y) - 1):
                for i in range(n):
                    spans.append((f"{kind}.{j}.{i}", (c[i], CUTS_Y[j], min(c[i + 1] + lap, x1 + (lap if kind != "side.r" else 0)), min(CUTS_Y[j + 1] + lap, H))))
        for (name, _), t in zip(spans, ex.map(tile, [(*b, base if n.startswith("back") else wide) for n, b in spans], chunksize=8)):
            pics[name] = t
        paper = [(n, (b[0], max(b[1], EDGE), *b[2:])) for n, b in spans if n.startswith("back") and b[1] >= PAPER]
        for (name, _), t in zip(paper, ex.map(tile, [(*b, turned) for _, b in paper], chunksize=8)):
            pics[name.replace("back", "sheet")] = t
        for n in range(48):
            x0, y0, x1, y1 = pics[f"patch.{n}"]
            pics[f"patch.{n}"] = tile((x0 + SIDE, y0, x1 + SIDE, y1, base))
        pics["result.w"], pics["result.b"] = result("0-1"), result("1-0")
    big = [(n, p[1], p[2]) for n, p in pics.items() if p[1] > 255 or p[2] > 255]
    with zipfile.ZipFile(ROOT / "pictures.zip", "w") as z:
        for n, p in pics.items():
            z.writestr(n + ".png", p[0])
        z.writestr("index.json", json.dumps({n: p[1:] for n, p in pics.items()}))
        z.writestr("squares.json", (RAW / "squares.json").read_text())
    kinds = {}
    for n, p in pics.items():
        k = "shade" if n.startswith("shade") else "aside" if ".aside." in n else "men" if "@" in n and "." not in n else "fallen" if "@" in n else n.split(".")[0]
        a = kinds.setdefault(k, [0, 0]); a[0] += 1; a[1] += len(p[0])
    print({k: f"{n} pictures, {b / 1e6:.1f} MB" for k, (n, b) in kinds.items()}, "missing", missing, "too big", big[:5])


if __name__ == "__main__":
    main()
