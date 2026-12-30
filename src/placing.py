"""The kerning table. Every picture hangs from the same point; these rules carry each one to its place.

Movement is a flip book. Each frame is an OpenType feature that nudges the travelling piece a bit further along:
mv01 is just after it leaves its square, mv23 just before it lands, and with no feature on it has arrived.
up01..up05 do the same for picking a piece up. (Font axes work too, but browsers treat every axis value as a new
font and decode the whole photograph again, which brought it down to 12 pictures a second.)"""
import math
from fontTools.otlLib.builder import buildSinglePos, buildValue
from machine import SQUARES, MEN, FILES
from shaping import WRITTEN, CELLS
from tables import SKIP_BASE, SKIP_LIG

FRAMES, UPS = 24, 6
HELD = 40                                                          # how high a piece is lifted, in picture pixels
HOP = {"N": 66, "K": 14, "P": 10, "B": 16, "R": 14, "Q": 18}       # and how much higher it goes on the way
ease = lambda t: t * t * (3 - 2 * t)


def place(R, index, squares):
    """Returns {feature: rules} for the frames of movement."""
    known, frames = set(R.order), {}
    value = lambda x=0, y=0: {"XPlacement": round(x), "YPlacement": round(-y)}

    def single(mapping, **k):
        return R._add("GPOS", 1, buildSinglePos({g: buildValue(v) for g, v in mapping.items() if g in known}, R.gid), **k)
    top = dict(top=True)
    # A filter hides glyphs from a rule, and that includes the glyph asking. So the asking is done by a rule without one.
    ask = lambda men, rule, **k: R.patterns([([], [men], [], [(0, rule)])], table="GPOS", **k)
    single({n: value(p[2], p[3]) for n, p in index.items() if n in known}, **top)

    # ---- handwriting: each letter moves right by the width of the letters before it
    pens = {f"pen.{c}.{n}" for c in WRITTEN for n in range(CELLS)}
    steps, cls = {}, {}
    for p in sorted(pens):
        w = (round(index[p][4]), round(index[p][5]))
        steps.setdefault(w, len(steps) + 1); cls[p] = steps[w]
    by = {w: single({p: value(*w) for p in pens}) for w in steps}
    for back in range(1, 9):
        if back == 1:
            R.class_rules([(pens, cls, {}, None, {0: [([i], [], [(0, by[w])]) for w, i in steps.items()]})], table="GPOS", **top)
        else:       # reach past the nearer letters, whatever they are
            groups = {}
            for p in pens:
                groups.setdefault(cls[p], set()).add(p)
            R.patterns([([pens] * (back - 1) + [groups[i]], [pens], [], [(0, by[w])]) for w, i in steps.items()], table="GPOS", **top)

    # ---- a piece in the hand
    size = lambda s: .72 + .28 * (squares[s][1] - squares["a8"][1]) / (squares["a1"][1] - squares["a8"][1])
    standing = [f"{m}@{s}" for s in SQUARES for m in MEN if f"{m}@{s}" in known]
    shades = ["shade." + m for m in standing]
    every = standing + shades

    def raised(part):
        answers = []
        for name, glyph in R.names["lifted"].items():
            c, k = name[0], name[1:]
            go = {}
            for h in [f"{c}P@{s}" for s in SQUARES if s[0] == k] if k in FILES else [f"{c}{k}@{s}" for s in SQUARES]:
                up = HELD * size(h[-2:]) * part
                go |= {h: value(0, -up), "shade." + h: value(up * .55, up * .12)}
            answers.append(([glyph], single(go)))
        return ask(every, look(R, every, answers))
    R.top["GPOS"].append(raised(1))
    for n in range(1, UPS):
        frames[f"up{n:02}"] = [raised(ease(n / UPS) - 1)]       # still this far from being right up

    # ---- a piece on its way: it starts where it came from, and hops
    at, num = squares, {s: i for i, s in enumerate(SQUARES)}
    came, went, castled = R.names["came"], R.names["went"], R.names["castled"]
    route = set(came.values()) | set(went.values())
    seen = dict(table="GPOS", flag=SKIP_BASE | SKIP_LIG, only=route)
    rooks = [p + f"{c}R@{f}{r}" for p in ("", "shade.") for c, r in (("w", 1), ("b", 8)) for f in "df"]
    for n in range(1, FRAMES):
        t = n / FRAMES
        left, arc = 1 - ease(t), math.sin(math.pi * t) ** .8
        leave = {}
        for g in every:
            s, m = g[-2:], g.split("@")[0][-1]
            hop = (HELD * left + HOP[m] * arc) * size(s)
            x, y = (hop * .55, hop * .12) if g.startswith("shade") else (0, -hop)
            leave[g] = value(x - at[s][0] * left, y - at[s][1] * left)
        leave = single(leave)
        src = R.patterns([([set(went.values()), {came[s]}], [set(every)], [],
                           [(0, single({g: value(at[s][0] * left, at[s][1] * left) for g in every}))]) for s in SQUARES], **seen)
        travel = R.class_rules([(every, {went[s]: num[s] + 1 for s in SQUARES}, {g: num[g[-2:]] for g in every}, None,
                                 {num[s]: [([num[s] + 1], [], [(0, leave), (0, src)])] for s in SQUARES})], **seen)
        answers = []
        for k, glyph in castled.items():
            r = "1" if k[0] == "w" else "8"
            a, b = ("h" + r, "f" + r) if k[1] == "K" else ("a" + r, "d" + r)
            answers.append(([glyph], single({p + f"{k[0]}R@{b}": value((at[a][0] - at[b][0]) * left, (at[a][1] - at[b][1]) * left) for p in ("", "shade.")})))
        frames[f"mv{n:02}"] = [ask(every, travel), ask(rooks, look(R, rooks, answers + [(went.values(), None)]))]
    return frames


def look(R, asking, answers):
    before, only, rules = {}, set(), []
    for i, (glyphs, rule) in enumerate(answers, 1):
        glyphs = list(glyphs)
        before.update({g: i for g in glyphs}); only |= set(glyphs)
        rules.append(([i], [], [(0, rule)] if rule is not None else []))
    return R.class_rules([(asking, before, {}, None, {0: rules})], table="GPOS", flag=SKIP_BASE | SKIP_LIG, only=only)
