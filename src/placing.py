"""The kerning table. Every picture hangs from the same point; these rules carry each one to its place,
and two font axes make pieces travel: LIFT (0 on the board, 1 in the hand) and MOVE (0 where the piece
came from, 1 where it is going)."""
from fontTools.otlLib.builder import buildSinglePos, buildValue
from fontTools.varLib.builder import buildVarDevTable
from fontTools.varLib.varStore import OnlineVarStoreBuilder
from machine import SQUARES, MEN, FILES
from shaping import WRITTEN, CELLS
from tables import SKIP_BASE, SKIP_LIG

# where on the axes each change is felt. The hop is an arc made of three peaks.
FELT = [{"MOVE": (-1, -1, 0)}, {"MOVE": (-1, -.5, 0)}, {"MOVE": (-.5, -.25, 0)}, {"MOVE": (-1, -.75, -.5)}, {"LIFT": (-1, -1, 0)}]
HOP = {"N": 92, "K": 34, "P": 30, "B": 36, "R": 34, "Q": 38}       # how high a hand carries each piece, in picture pixels


def place(R, index, squares):
    known = set(R.order)
    store = OnlineVarStoreBuilder(["MOVE", "LIFT"])
    seen = {}

    def value(x=0, y=0, along=(0, 0), arc=(0, 0), up=(0, 0)):
        """x, y in picture pixels, y downwards. The others are how far away the glyph is when an axis is not at rest."""
        v = {"XPlacement": round(x), "YPlacement": round(-y)}
        for axis, sign, key in ((0, 1, "XPlaDevice"), (1, -1, "YPlaDevice")):
            hop = sign * arc[axis]
            d = tuple(round(v) for v in (sign * along[axis], hop, hop * .22, hop * .22, sign * up[axis]))
            if any(d):
                supports = tuple(i for i in range(5) if d[i])
                k = (supports, tuple(d[i] for i in supports))
                if k not in seen:
                    store.setSupports([FELT[i] for i in supports])
                    seen[k] = store.storeDeltas(list(k[1]))
                v[key] = seen[k]
        return v

    def single(mapping, **k):
        final = {g: buildValue({a: buildVarDevTable(b) if a.endswith("Device") else b for a, b in v.items()}) for g, v in mapping.items() if g in known}
        return R._add("GPOS", 1, buildSinglePos(final, R.gid), **k)
    top = dict(top=True)
    # A filter hides glyphs from a rule, and that includes the glyph asking. So the asking is done by a rule without one.
    ask = lambda men, rule: R.patterns([([], [men], [], [(0, rule)])], table="GPOS", **top)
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
    men = lambda s: [f"{m}@{s}" for m in MEN if f"{m}@{s}" in known]
    size = lambda s: .72 + .28 * (squares[s][1] - squares["a8"][1]) / (squares["a1"][1] - squares["a8"][1])
    answers = []
    for name, glyph in R.names["lifted"].items():
        c, k = name[0], name[1:]
        held = [f"{c}P@{s}" for s in SQUARES if s[0] == k] if k in FILES else [f"{c}{k}@{s}" for s in SQUARES]
        go = {}
        for h in held:
            if h in known:
                up = 40 * size(h[-2:])
                go[h] = value(0, -up, up=(0, up))
                go["shade." + h] = value(up * .55, up * .12, up=(-up * .55, -up * .12))
        answers.append(([glyph], single(go)))
    standing = [m for s in SQUARES for m in men(s)]
    shades = ["shade." + m for m in standing]
    ask(standing + shades, look(R, standing + shades, answers))

    # ---- a piece on its way: it starts where it came from, and hops
    at = {s: squares[s] for s in SQUARES}
    came, went, castled = R.names["came"], R.names["went"], R.names["castled"]
    route = set(came.values()) | set(went.values())
    leave = {}
    for g in standing + shades:
        s, m = g[-2:], g.split("@")[0][-2:]
        hop = HOP[m[1]] * size(s)
        arc = (hop * .5, hop * .1) if g.startswith("shade") else (0, -hop)
        leave[g] = value(along=(-at[s][0], -at[s][1]), arc=arc)
    leave = single(leave)
    add = {s: single({g: value(along=at[s]) for g in standing + shades}) for s in SQUARES}
    src = R.patterns([([set(went.values()), {came[s]}], [set(standing + shades)], [], [(0, add[s])]) for s in SQUARES],
                     table="GPOS", flag=SKIP_BASE | SKIP_LIG, only=route)
    num = {s: i for i, s in enumerate(SQUARES)}
    travel = R.class_rules([(standing + shades, {went[s]: num[s] + 1 for s in SQUARES}, {g: num[g[-2:]] for g in standing + shades}, None,
                    {num[s]: [([num[s] + 1], [], [(0, leave), (0, src)])] for s in SQUARES})],
                  table="GPOS", flag=SKIP_BASE | SKIP_LIG, only=route)
    ask(standing + shades, travel)
    answers = []
    for k, glyph in castled.items():
        r = "1" if k[0] == "w" else "8"
        a, b = ("h" + r, "f" + r) if k[1] == "K" else ("a" + r, "d" + r)
        d = (at[a][0] - at[b][0], at[a][1] - at[b][1])
        answers.append(([glyph], single({p + f"{k[0]}R@{b}": value(along=d, arc=(0, 0)) for p in ("", "shade.")})))
    rooks = [p + f"{c}R@{f}{r}" for p in ("", "shade.") for c, r in (("w", 1), ("b", 8)) for f in "df"]
    ask(rooks, look(R, rooks, answers + [(went.values(), None)]))
    return store.finish()


def look(R, asking, answers):
    before, only, rules = {}, set(), []
    for i, (glyphs, rule) in enumerate(answers, 1):
        glyphs = list(glyphs)
        before.update({g: i for g in glyphs}); only |= set(glyphs)
        rules.append(([i], [], [(0, rule)] if rule is not None else []))
    return R.class_rules([(asking, before, {}, None, {0: rules})], table="GPOS", flag=SKIP_BASE | SKIP_LIG, only=only)
