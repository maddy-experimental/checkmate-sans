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
    """The rule book for one side. states: {name: (kind, place, {what is there: next state}, otherwise)}.

    Kind J is a job, W a walker. Both sides use the same state names with their own rules behind them, which
    halves the number of glyphs. That matters: in HarfBuzz 14, which Chrome uses, glyph 32768 + n can spoil
    the lookups of glyph n, so the whole font has to stay below 32768 glyphs."""

    def __init__(self, me):
        self.me, self.enemy = me, OTHER[me]
        self.states = {}
        self.found = {}     # a job that has settled on a piece: name -> (piece, from, to, how, next, finished)
        self.castles = {}   # the three squares a castling king touches, one after the other
        self.start = {}     # which walker starts for a job that is waiting for one
        self.expand = {}    # walkers that turn into several
        self.moves(); self.pawns(); self.castling(); self.attacks(); self.checks(); self.falling()

    def add(self, name, kind, place, then, otherwise):
        self.states[name] = (kind, place, then, otherwise)

    # ---- typed moves -> which piece
    def moves(self):
        me = self.me
        for p in "KQRBN":
            for to in SQUARES:
                self.add(f"J.{p}.{to}", "J", to, {me + q: "job.no" for q in PIECES}, f"S.{p}.{to}.0.0")
                rays = lines(to, p)
                for i, r in enumerate(rays):
                    beyond = f"S.{p}.{to}.{i + 1}.0" if i + 1 < len(rays) else "job.no"
                    for j, s in enumerate(r):
                        f = f"F.{p}.{to}.{s}"
                        on = f"S.{p}.{to}.{i}.{j + 1}" if j + 1 < len(r) else beyond
                        self.add(f"S.{p}.{to}.{i}.{j}", "J", s, {EMPTY: on, me + p: f}, beyond)
                        self.found[f] = (p, s, to, "", beyond, "job.yes")

    def pawns(self):
        me, ahead = self.me, FORWARD[self.me]
        nowhere = {"w": "12", "b": "78"}[me]            # ranks a pawn never moves to
        double, passing = {"w": "46", "b": "53"}[me]

        def settle(s, to, how=""):
            f = f"F.P{how}.{to}.{s}"
            self.found[f] = ("P", s, to, how, "job.no", "job.yes" + ("." + to[0] if how == "2" else ""))
            return f
        for to in SQUARES:
            a, never = f"J.P.{to}", to[1] in nowhere
            self.add(a, "J", to, {} if never else {EMPTY: f"P.{to}.1"}, "job.no")
            if not never:
                one, two = step(to, (0, -ahead)), step(to, (0, -2 * ahead))
                then = {me + "P": settle(one, to)}
                if to[1] == double:
                    then[EMPTY] = f"P.{to}.2"
                    self.add(f"P.{to}.2", "J", two, {me + "P": settle(two, to, "2")}, "job.no")
                self.add(f"P.{to}.1", "J", one, then, "job.no")
            for g in FILES:
                a, then = f"X.{g}.{to}", {}
                if not never and abs(FILES.index(g) - FILES.index(to[0])) == 1:
                    s = g + step(to, (0, -ahead))[1]
                    then = {self.enemy + p: a + ".1" for p in "QRBNP"}
                    self.add(a + ".1", "J", s, {me + "P": settle(s, to)}, "job.no")
                    if to[1] == passing:
                        then[EMPTY] = a + ".e"
                        self.add(a + ".e", "J", "passing", {to[0]: a + ".e1"}, "job.no")
                        self.add(a + ".e1", "J", s, {me + "P": settle(s, to, "e")}, "job.no")
                self.add(f"J.x{g}.{to}", "J", to, then, "job.no")

    def castling(self):
        r = {"w": "1", "b": "8"}[self.me]
        for side, between, path in (("K", "fg", "efg"), ("Q", "dcb", "edc")):
            self.add(f"J.O{side}", "J", "home." + self.me + side, {"yes": f"O.{side}.0"}, "job.no")
            for i, f in enumerate(between):
                self.add(f"O.{side}.{i}", "J", f + r, {EMPTY: f"O.{side}.{i + 1}" if i + 1 < len(between) else f"C.{side}.0"}, "job.no")
            for i, f in enumerate(path):
                self.castles[f"C.{side}.{i}"] = f"C.{side}.{i + 1}" if i < 2 else f"job.castle.{self.me}{side}"
                self.start[f"C.{side}.{i}"] = f"A.{f + r}.0.0"

    # ---- is this square attacked?
    def look_out(self, s):
        """Rays from a square, each step with the enemy men that would attack along it."""
        enemy, out = self.enemy, []
        for d in ORTHO + DIAG:
            r = ray(s, d)
            if r:
                slide = "QR" if d in ORTHO else "QB"
                steps = []
                for n, x in enumerate(r):
                    who = slide + ("K" if n == 0 else "")
                    if n == 0 and d in DIAG and d[1] == FORWARD[self.me]:
                        who += "P"
                    steps.append((x, {enemy + p for p in who}))
                out.append((d, steps))
        for d in KNIGHT:
            if step(s, d):
                out.append((d, [(step(s, d), {enemy + "N"})]))
        return out

    def attacks(self):
        self.add("A", "W", "king." + self.me, {s: f"A.{s}.0.0" for s in SQUARES}, "safe")
        for s in SQUARES:
            rays = self.look_out(s)
            for i, (d, steps) in enumerate(rays):
                beyond = f"A.{s}.{i + 1}.0" if i + 1 < len(rays) else "safe"
                for j, (x, who) in enumerate(steps):
                    on = f"A.{s}.{i}.{j + 1}" if j + 1 < len(steps) else beyond
                    # the king itself is see-through, so it can't hide behind its own back
                    self.add(f"A.{s}.{i}.{j}", "W", x, {**{m: "hit" for m in who}, EMPTY: on, self.me + "K": on}, beyond)

    # ---- is it mate? (A pinned man answers "something else is here", so nobody counts on it.)
    def checks(self):
        me, enemy, king = self.me, self.enemy, "king." + self.me
        for i, d in enumerate(ORTHO + DIAG):
            self.add(f"pin.{i}", "W", king, {k: f"pin.{i}.{step(k, d)}" for k in SQUARES if step(k, d)}, "nil")
            self.add(f"out.{i}", "W", king, {k: f"out.{step(k, d)}" for k in SQUARES if step(k, d)}, "nil")
            for s in SQUARES:
                n = step(s, d)
                own = {me + p: f"pin.{i}.{n}.{s}" if n else "nil" for p in "QRBNP"}
                self.add(f"pin.{i}.{s}", "W", s, {**own, EMPTY: f"pin.{i}.{n}" if n else "nil"}, "nil")
                for x in ray(s, d):
                    m = step(x, d)
                    self.add(f"pin.{i}.{x}.{s}", "W", x, {**{enemy + p: f"pinned.{s}" for p in ("QR" if d in ORTHO else "QB")},
                                                          EMPTY: f"pin.{i}.{m}.{s}" if m else "nil"}, "nil")
        for s in SQUARES:           # a square the king might run to
            self.add(f"out.{s}", "W", s, {me + p: "nil" for p in PIECES}, f"A.{s}.0.0")
        # who gives check? A finished one turns into: the news, and a helper for every square that would answer it
        for i, d in enumerate(ORTHO + DIAG + KNIGHT):
            kings = {}
            for k in SQUARES:
                if not step(k, d):
                    continue
                kings[k] = f"chk.{i}.{k}.0"
                steps = dict(self.look_out(k))[d]
                for j, (x, who) in enumerate(steps):
                    found = f"by.{me}.{i}.{k}.{j}"
                    on = f"chk.{i}.{k}.{j + 1}" if j + 1 < len(steps) else "nil"
                    self.add(f"chk.{i}.{k}.{j}", "W", x, {**{m: found for m in who}, EMPTY: on}, "nil")
                    answer = [f"H.{x}.0.0", f"hx.{x}.0"]
                    for y, _ in steps[:j]:
                        answer += [f"H.{y}.0.0"] + ([f"hp.{y}"] if y[1] not in {"w": "12", "b": "78"}[me] else [])
                    self.expand[found] = ["check"] + answer
            self.add(f"chk.{i}", "W", king, kings, "nil")
        back = -FORWARD[me]
        for t in SQUARES:           # can a piece (not king, not pawn) get to t?
            rays = [(ray(t, d), "QR" if d in ORTHO else "QB") for d in ORTHO + DIAG] + [(ray(t, d, 1), "N") for d in KNIGHT]
            rays = [r for r in rays if r[0]]
            for i, (r, who) in enumerate(rays):
                beyond = f"H.{t}.{i + 1}.0" if i + 1 < len(rays) else "nil"
                for j, s in enumerate(r):
                    self.add(f"H.{t}.{i}.{j}", "W", s, {**{me + p: "help" for p in who}, EMPTY: f"H.{t}.{i}.{j + 1}" if j + 1 < len(r) else beyond}, beyond)
            # a pawn capturing on t, or capturing a pawn on t in passing
            tries = [("", s) for s in (step(t, (-1, back)), step(t, (1, back))) if s]
            if t[1] == {"w": "5", "b": "4"}[me]:
                tries += [("e", s) for s in (step(t, (-1, 0)), step(t, (1, 0))) if s]
            if not tries:
                self.add(f"hx.{t}.0", "W", t, {}, "nil")
            for i, (how, s) in enumerate(tries):
                n, on = f"hx.{t}.{i}", f"hx.{t}.{i + 1}" if i + 1 < len(tries) else "nil"
                if how:
                    self.add(n, "W", "passing", {t[0]: n + ".s"}, on)
                    n += ".s"
                self.add(n, "W", s, {me + "P": "help"}, on)
            if t[1] not in {"w": "12", "b": "78"}[me]:      # a pawn stepping in between
                one, two = step(t, (0, back)), step(t, (0, 2 * back))
                then = {me + "P": "help"}
                if t[1] == {"w": "4", "b": "5"}[me]:
                    then[EMPTY] = f"hp.{t}.2"
                    self.add(f"hp.{t}.2", "W", two, {me + "P": "help"}, "nil")
                self.add(f"hp.{t}", "W", one, then, "nil")

    # ---- which way does a mated king fall? Towards an empty square if there is one.
    def falling(self):
        for s in SQUARES:
            ways = [(w, step(s, d)) for w, d in (("right", (1, 0)), ("left", (-1, 0)), ("near", (0, -1)))]
            ways = [(w, x) for w, x in ways if x]
            for i, (w, x) in enumerate(ways):
                on = f"fall.{s}.{i + 1}" if i + 1 < len(ways) else f"{self.me}K.{ways[0][0]}@{s}"
                self.add(f"fall.{s}.{i}", "W", x, {EMPTY: f"{self.me}K.{w}@{s}"}, on)


if __name__ == "__main__":
    books = [Machine(c) for c in "wb"]
    print(len({n for m in books for n in m.states}), "states,", len({n for m in books for n in m.found}), "settled moves")
