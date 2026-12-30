"""Chess as a machine that only knows one instruction.

A state is a glyph. Each state looks at one place (a square, or a note such as whose turn it is),
finds the most recent glyph in the text that says something about that place, and turns into the
next state. The text already typed is the memory: nothing is ever overwritten, later glyphs simply
win over earlier ones.

Jobs work out what a typed move means. Walkers check whether a square is attacked, whether a piece
is pinned, and whether a check can be answered.
"""
FILES, RANKS = "abcdefgh", "12345678"
SQUARES = [f + r for r in RANKS for f in FILES]
PIECES = "KQRBNP"
MEN = [c + p for c in "wb" for p in PIECES]
OTHER = {"w": "b", "b": "w"}
ORTHO, DIAG = [(1, 0), (-1, 0), (0, 1), (0, -1)], [(1, 1), (1, -1), (-1, 1), (-1, -1)]
KNIGHT = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)]
FORWARD = {"w": 1, "b": -1}
EMPTY = "."


def step(s, d, n=1):
    f, r = FILES.index(s[0]) + d[0] * n, RANKS.index(s[1]) + d[1] * n
    return FILES[f] + RANKS[r] if 0 <= f < 8 and 0 <= r < 8 else None


def ray(s, d, reach=7):
    out = [step(s, d, n) for n in range(1, reach + 1)]
    return [x for x in out if x]


def lines(s, piece):
    """The squares a piece could have come from, grouped in rays that stop at the first piece met."""
    if piece == "N":
        rays = [ray(s, d, 1) for d in KNIGHT]
    elif piece == "K":
        rays = [ray(s, d, 1) for d in ORTHO + DIAG]
    else:
        rays = [ray(s, d) for d in (ORTHO if piece in "QR" else []) + (DIAG if piece in "QB" else [])]
    return [r for r in rays if r]


def event(square, man):
    return f"{square}={man}"


class Machine:
    """states: {name: (kind, place, {what is there: next state}, otherwise)}. kind J is a job, W a walker."""

    def __init__(self):
        self.states = {}
        self.found = {}     # a job that has settled on a piece: name -> (colour, piece, from, to, how, next, finished)
        self.castles = {}   # colour + side
        self.start = {}     # which walker starts for a job that is waiting for one
        self.expand = {}    # walkers that turn into several
        self.moves(); self.pawns(); self.castling(); self.attacks(); self.checks(); self.falling()

    def add(self, name, kind, place, then, otherwise):
        self.states[name] = (kind, place, then, otherwise)

    # ---- typed moves -> which piece
    def moves(self):
        for p in "KQRBN":
            for to in SQUARES:
                self.add(f"J.{p}.{to}", "J", "turn", {c: f"J.{c}.{p}.{to}" for c in "wb"}, "job.no")
                for c in "wb":
                    first = f"S.{c}{p}.{to}.0.0"
                    self.add(f"J.{c}.{p}.{to}", "J", to, {c + q: "job.no" for q in PIECES}, first)
                    rays = lines(to, p)
                    for i, r in enumerate(rays):
                        beyond = f"S.{c}{p}.{to}.{i + 1}.0" if i + 1 < len(rays) else "job.no"
                        for j, s in enumerate(r):
                            f = f"F.{c}{p}.{to}.{s}"
                            on = f"S.{c}{p}.{to}.{i}.{j + 1}" if j + 1 < len(r) else beyond
                            self.add(f"S.{c}{p}.{to}.{i}.{j}", "J", s, {EMPTY: on, c + p: f}, beyond)
                            self.found[f] = (c, p, s, to, "", beyond, "job.yes")

    def pawns(self):
        def settle(c, s, to, how=""):
            f = f"F.{c}P{how}.{to}.{s}"
            self.found[f] = (c, "P", s, to, how, "job.no", "job.yes" + ("." + to[0] if how == "2" else ""))
            return f
        for to in SQUARES:
            f, r = to
            ways = {}
            for c in "wb":
                if r in {"w": "12", "b": "78"}[c]:
                    continue
                one, two = step(to, (0, -FORWARD[c])), step(to, (0, -2 * FORWARD[c]))
                a = f"P.{c}.{to}"
                ways[c] = a
                self.add(a, "J", to, {EMPTY: a + ".1"}, "job.no")
                then = {c + "P": settle(c, one, to)}
                if r == {"w": "4", "b": "5"}[c]:
                    then[EMPTY] = a + ".2"
                    self.add(a + ".2", "J", two, {c + "P": settle(c, two, to, "2")}, "job.no")
                self.add(a + ".1", "J", one, then, "job.no")
            self.add(f"J.P.{to}", "J", "turn", ways, "job.no")
            for g in FILES:
                ways = {}
                for c in "wb":
                    s = step(to, (FILES.index(g) - FILES.index(f), -FORWARD[c]))
                    if abs(FILES.index(g) - FILES.index(f)) != 1 or r in {"w": "12", "b": "78"}[c]:
                        continue
                    a = f"X.{c}.{g}.{to}"
                    ways[c] = a
                    then = {OTHER[c] + p: a + ".1" for p in "QRBNP"}
                    self.add(a + ".1", "J", s, {c + "P": settle(c, s, to)}, "job.no")
                    if r == {"w": "6", "b": "3"}[c]:          # in passing
                        then[EMPTY] = a + ".e"
                        self.add(a + ".e", "J", "passing", {f: a + ".e1"}, "job.no")
                        self.add(a + ".e1", "J", s, {c + "P": settle(c, s, to, "e")}, "job.no")
                    self.add(a, "J", to, then, "job.no")
                self.add(f"J.x{g}.{to}", "J", "turn", ways, "job.no")

    def castling(self):
        for side, between, path in (("K", "fg", "efg"), ("Q", "dcb", "edc")):
            self.add(f"J.O{side}", "J", "turn", {c: f"O.{c}{side}" for c in "wb"}, "job.no")
            for c, r in (("w", "1"), ("b", "8")):
                a = f"O.{c}{side}"
                self.add(a, "J", "home." + c + side, {"yes": f"{a}.0"}, "job.no")
                for i, f in enumerate(between):
                    self.add(f"{a}.{i}", "J", f + r, {EMPTY: f"{a}.{i + 1}" if i + 1 < len(between) else f"C.{c}{side}.0"}, "job.no")
                for i, f in enumerate(path):
                    done = f"C.{c}{side}.{i + 1}" if i < 2 else f"job.castle.{c}{side}"
                    self.castles[f"C.{c}{side}.{i}"] = done
                    self.start[f"C.{c}{side}.{i}"] = f"A.{c}.{f + r}.0.0"

    # ---- is this square attacked?
    def look_out(self, c, s):
        """Rays from a square, each step with the enemy men that would attack along it."""
        enemy, out = OTHER[c], []
        for d in ORTHO + DIAG:
            r = ray(s, d)
            if r:
                slide = "QR" if d in ORTHO else "QB"
                steps = []
                for n, x in enumerate(r):
                    who = slide + ("K" if n == 0 else "")
                    if n == 0 and d in DIAG and d[1] == FORWARD[c]:
                        who += "P"
                    steps.append((x, {enemy + p for p in who}))
                out.append((d, steps))
        for d in KNIGHT:
            if step(s, d):
                out.append((d, [(step(s, d), {enemy + "N"})]))
        return out

    def attacks(self):
        for c in "wb":
            self.add(f"A.{c}", "W", "king." + c, {s: f"A.{c}.{s}.0.0" for s in SQUARES}, "safe")
            for s in SQUARES:
                rays = self.look_out(c, s)
                for i, (d, steps) in enumerate(rays):
                    beyond = f"A.{c}.{s}.{i + 1}.0" if i + 1 < len(rays) else "safe"
                    for j, (x, who) in enumerate(steps):
                        on = f"A.{c}.{s}.{i}.{j + 1}" if j + 1 < len(steps) else beyond
                        # the king itself is see-through, so it can't hide behind its own back
                        self.add(f"A.{c}.{s}.{i}.{j}", "W", x, {**{m: "hit" for m in who}, EMPTY: on, c + "K": on}, beyond)

    # ---- is it mate?
    def checks(self):
        for i, d in enumerate(ORTHO + DIAG):
            slide = "QR" if d in ORTHO else "QB"
            self.add(f"pin.{i}", "W", "turn", {c: f"pin.{c}.{i}" for c in "wb"}, "nil")
            self.add(f"out.{i}", "W", "turn", {c: f"out.{c}.{i}" for c in "wb"}, "nil")
            for c in "wb":
                kings = {}
                run = {}
                for k in SQUARES:
                    if step(k, d):
                        kings[k] = f"pin.{c}.{i}.{step(k, d)}"
                        run[k] = f"out.{c}.{step(k, d)}"
                self.add(f"pin.{c}.{i}", "W", "king." + c, kings, "nil")
                self.add(f"out.{c}.{i}", "W", "king." + c, run, "nil")
                for s in SQUARES:
                    n = step(s, d)
                    own = {c + p: f"pin.{c}.{i}.{n}.{s}" if n else "nil" for p in "QRBNP"}
                    self.add(f"pin.{c}.{i}.{s}", "W", s, {**own, EMPTY: f"pin.{c}.{i}.{n}" if n else "nil"}, "nil")
                    for j, x in enumerate(ray(s, d)):
                        m = step(x, d)
                        self.add(f"pin.{c}.{i}.{x}.{s}", "W", x, {**{OTHER[c] + p: f"pinned.{s}" for p in slide},
                                                                  EMPTY: f"pin.{c}.{i}.{m}.{s}" if m else "nil"}, "nil")
        for c in "wb":
            for s in SQUARES:       # a square the king might run to
                self.add(f"out.{c}.{s}", "W", s, {c + p: "nil" for p in PIECES}, f"R.{c}.{s}.0.0")
                rays = self.look_out(c, s)
                for i, (d, steps) in enumerate(rays):
                    beyond = f"R.{c}.{s}.{i + 1}.0" if i + 1 < len(rays) else "escape"
                    for j, (x, who) in enumerate(steps):
                        on = f"R.{c}.{s}.{i}.{j + 1}" if j + 1 < len(steps) else beyond
                        self.add(f"R.{c}.{s}.{i}.{j}", "W", x, {**{m: "nil" for m in who}, EMPTY: on, c + "K": on}, beyond)
        # who gives check? A finished one turns into: the news, and a helper for every square that would answer it
        for i in range(16):
            self.add(f"chk.{i}", "W", "turn", {c: f"chk.{c}.{i}" for c in "wb"}, "nil")
            for c in "wb":
                kings = {}
                for k in SQUARES:
                    d = (ORTHO + DIAG + KNIGHT)[i]
                    if not step(k, d):
                        continue
                    kings[k] = f"chk.{c}.{i}.{k}.0"
                    steps = dict((dd, st) for dd, st in self.look_out(c, k))[d]
                    for j, (x, who) in enumerate(steps):
                        found = f"by.{c}.{i}.{k}.{j}"
                        on = f"chk.{c}.{i}.{k}.{j + 1}" if j + 1 < len(steps) else "nil"
                        self.add(f"chk.{c}.{i}.{k}.{j}", "W", x, {**{m: found for m in who}, EMPTY: on}, "nil")
                        help_ = [f"H.{c}.{x}.0.0", f"hx.{c}.{x}.0"]
                        for y, _ in steps[:j]:
                            help_ += [f"H.{c}.{y}.0.0"] + ([f"hp.{c}.{y}.0"] if y[1] not in {"w": "12", "b": "78"}[c] else [])
                        self.expand[found] = ["check"] + help_
                self.add(f"chk.{c}.{i}", "W", "king." + c, kings, "nil")
        for c in "wb":
            for t in SQUARES:       # can a piece (not king, not pawn) get to t?
                rays = [(d, ray(t, d), "QR" if d in ORTHO else "QB") for d in ORTHO + DIAG]
                rays += [(d, ray(t, d, 1), "N") for d in KNIGHT]
                rays = [r for r in rays if r[1]]
                for i, (d, r, who) in enumerate(rays):
                    beyond = f"H.{c}.{t}.{i + 1}.0" if i + 1 < len(rays) else "nil"
                    for j, s in enumerate(r):
                        n = f"H.{c}.{t}.{i}.{j}"
                        on = f"H.{c}.{t}.{i}.{j + 1}" if j + 1 < len(r) else beyond
                        self.add(n, "W", s, {**{c + p: n + ".p" for p in who}, EMPTY: on}, beyond)
                        self.add(n + ".p", "W", "pin." + s, {"yes": beyond}, "help")
                back = -FORWARD[c]
                # a pawn capturing on t, or capturing a pawn on t in passing
                tries = [("", s, "help") for s in (step(t, (-1, back)), step(t, (1, back))) if s]
                if t[1] == {"w": "5", "b": "4"}[c]:
                    tries += [("e", s, "help") for s in (step(t, (-1, 0)), step(t, (1, 0))) if s]
                self.chain(f"hx.{c}.{t}", tries, c, t)
                if t[1] not in {"w": "12", "b": "78"}[c]:
                    one, two = step(t, (0, back)), step(t, (0, 2 * back))
                    a = f"hp.{c}.{t}.0"
                    self.add(a + ".p", "W", "pin." + one, {"yes": "nil"}, "help")
                    then = {c + "P": a + ".p"}
                    if t[1] == {"w": "4", "b": "5"}[c]:
                        then[EMPTY] = a + ".2"
                        self.add(a + ".2", "W", two, {c + "P": a + ".2p"}, "nil")
                        self.add(a + ".2p", "W", "pin." + two, {"yes": "nil"}, "help")
                    self.add(a, "W", one, then, "nil")

    # ---- which way does a mated king fall? Towards an empty square if there is one.
    def falling(self):
        for c in "wb":
            for s in SQUARES:
                ways = [(w, step(s, d)) for w, d in (("right", (1, 0)), ("left", (-1, 0)), ("near", (0, -1)))]
                ways = [(w, x) for w, x in ways if x]
                for i, (w, x) in enumerate(ways):
                    on = f"fall.{c}.{s}.{i + 1}" if i + 1 < len(ways) else f"{c}K.{ways[0][0]}@{s}"
                    self.add(f"fall.{c}.{s}.{i}", "W", x, {EMPTY: f"{c}K.{w}@{s}"}, on)

    def chain(self, name, tries, c, t):
        if not tries:
            tries = [("", None, "nil")]
        for i, (how, s, _) in enumerate(tries):
            on = f"{name}.{i + 1}" if i + 1 < len(tries) else "nil"
            n = f"{name}.{i}"
            if s is None:
                self.add(n, "W", "turn", {}, "nil"); continue
            if how == "e":
                self.add(n, "W", "passing", {t[0]: n + ".s"}, on)
                self.add(n + ".s", "W", s, {c + "P": n + ".p"}, on)
            else:
                self.add(n, "W", s, {c + "P": n + ".p"}, on)
            self.add(n + ".p", "W", "pin." + s, {"yes": on}, "help")


if __name__ == "__main__":
    m = Machine()
    print(len(m.states), "states,", len(m.found), "settled moves,", len(m.expand), "expansions")
