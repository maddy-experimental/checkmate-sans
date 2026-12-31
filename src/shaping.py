"""Everything between the keys you press and the picture: the font's substitution rules, in the order they run."""
from machine import *
from tables import Rules, BASE, LIG, MARK, FREE, SKIP_BASE, SKIP_LIG, SKIP_MARK

CELLS = 48                       # moves (half moves) on one score sheet
TURNS = CELLS * 8                # after that the count goes round the last sheet
BOTH = SKIP_BASE | SKIP_LIG
DRAWN_FROM_BACK = [f + r for r in reversed(RANKS) for f in FILES]
START = dict(zip([f + "1" for f in FILES], ["w" + p for p in "RNBQKBNR"]))
START |= {f + "8": "b" + p for f, p in zip(FILES, "RNBQKBNR")} | {f + "2": "wP" for f in FILES} | {f + "7": "bP" for f in FILES}

WRITTEN = "KQRBNabcdefgh12345678xO-=+#!?~"     # what the pen can write. ~ is a scribble
KEYS = {c: f"key.{c}" for c in WRITTEN if c != "~"}
KEYS |= {"n": "key.N", "k": "key.K", "q": "key.Q", "r": "key.R", "o": "key.O", "X": "key.x", "0": "key.0", "9": "key.9",
         " ": "gap", "\u00a0": "gap", ".": "gap", ",": "gap", ";": "gap", "*": "gap", "/": "key./"}


def build(back_tiles, side_tiles, sheet_tiles, lone_space=True):
    """Returns the rules. *_tiles are glyph names of the pieces of photograph that are always there. lone_space: does a space with nothing after it draw a board?"""
    R, books = Rules(), {c: Machine(c) for c in "wb"}
    g = R.glyph
    keys = dict(KEYS)
    for c in map(chr, range(33, 127)):
        keys.setdefault(c, "key.~")
    marks = {"key." + c for c in "=+#!?"}
    for n in sorted(set(keys.values())):
        g(n, MARK if n in marks else BASE)
    g("start", BASE); g("number", BASE)
    gaps = {"gap", "start", "number"}
    typed = set(keys.values())
    letters = typed - gaps
    promo = {p: g(f"promo.{p}") for p in "QRBN"}
    letters |= set(promo.values())

    # ---- the notes the machine keeps
    for s in SQUARES:
        for m in [EMPTY] + MEN:
            g(event(s, m))
    turn = [g(f"turn.{n}") for n in range(TURNS)]
    passing = {f: g(f"passing.{f}") for f in FILES}
    for n in ("nil", "slot", "cap", "passing.none", "passing.slot", "home", "pins", "check", "help", "escape", "end", "tail", "tail3",
              "cell", "mate.w", "mate.b", "book.w", "book.b", "cap.w", "cap.b"):
        g(n)
    for n in ("hit", "safe", "idle", "job", "file", "rank", "promo", "tail2", "tail2.check", "mate"):
        g(n, FREE)
    file_, rank_ = {f: g(f"file.{f}") for f in FILES}, {r: g(f"rank.{r}") for r in RANKS}
    g("file.any"); g("rank.any")
    want = {p: g(f"want.{p}") for p in "QRBN"}
    pinned = {s: g(f"pinned.{s}") for s in SQUARES}
    came, went = {s: g(f"from.{s}") for s in SQUARES}, {s: g(f"to.{s}") for s in SQUARES}
    castled = {k: g(f"castled.{k}") for k in ("wK", "wQ", "bK", "bQ")}
    lift = {k: g(f"lift.{k}") for k in list(PIECES[:5]) + list(FILES)}
    lifted = {c + k: g(f"lift.{c}.{k}") for c in "wb" for k in lift}
    taken = {m: g(f"taken.{m}") for m in MEN if m[1] != "K"}
    aside = {(m, n): g(f"{m}.aside.{n}") for m in taken for n in range(15)}
    cell = [g(f"cell.{n}") for n in range(CELLS)]
    patch = [g(f"patch.{n}") for n in range(CELLS)]
    strike = [g(f"strike.{n}") for n in range(CELLS)]
    g("newsheet"); g("sides"); g("result"); g("result.w"); g("result.b")
    pen = {(c, n): g(f"pen.{c}.{n}") for n in range(CELLS) for c in WRITTEN}
    for t in back_tiles + side_tiles + sheet_tiles:
        g(t)

    # ---- the men on the board
    for s in DRAWN_FROM_BACK:
        for m in MEN:
            if m[1] != "P" or s[1] not in "18":
                g(f"{m}@{s}"); g(f"shade.{m}@{s}")
        for c in "wb":
            for w in ("right", "left", "near"):
                g(f"{c}K.{w}@{s}")
        g(f"see.{s}", FREE); g(f"seeshade.{s}", FREE)

    # ---- the states, numbered so that all states looking at the same place sit together
    places, settled_moves = {}, {}
    for M in books.values():
        for n, (kind, place, *_) in M.states.items():
            places.setdefault((kind, place), {})[n] = True
        settled_moves |= {n: f[1] for n, f in M.found.items()}
    for (kind, place), names in places.items():
        for n in names:
            g(n, LIG if kind == "J" else FREE)
    for n in sorted(settled_moves, key=settled_moves.get):
        g(n, LIG)
    for n in list(books["w"].castles) + ["job.no", "job.yes"] + [f"job.yes.{f}" for f in FILES] + [f"job.castle.{k}" for k in castled]:
        g(n, LIG)
    expand = books["w"].expand | books["b"].expand
    for n in expand:            # not FREE: in a double check the first find would block the second walker's view
        g(n, MARK)
    by_rank = {r: g(f"job.{r}", FREE) for r in RANKS}
    by_square = {s: g(f"job.{s}", FREE) for s in SQUARES}
    R.freeze()

    # ==== reading what was typed ====================================================
    top = dict(top=True)
    everything = typed | gaps | set(promo.values())
    begin = [(0, R.multiple({k: ["start", k] for k in typed}))]
    R.patterns([([everything], [everything], [], [])] +
               ([] if lone_space else [([], [{"gap"}], [everything], begin), ([], [{"gap"}], [], [])]) +
               [([], [everything], [], begin)], **top)
    digits = {f"key.{d}" for d in range(1, 10)}
    number = R.single({k: "number" for k in digits | {"key.0", "key.-", "key./"}})
    R.patterns([([gaps], [digits], [], [(0, number)]),
                ([{"number"}], [{"key.0", "key.-", "key./"}], [], [(0, number)]),
                ([gaps], [{"key.0"}], [{"key.-"}, {"key.1"}], [(0, number)])], **top)
    to_promo = R.single({f"key.{p}": promo[p] for p in "QRBN"})
    pieces, files, ranks = [{f"key.{x}" for x in xs} for xs in ("QRBN", FILES, RANKS)]
    R.patterns([([{"key.="}], [pieces], [], [(0, to_promo)]),
                ([{"key.1", "key.8"}, files], [pieces], [], [(0, to_promo)])], **top)
    R.patterns([([gaps], [letters], [], [(0, R.multiple({k: ["cell", k] for k in letters}))])], **top)
    block = ["cap", "slot", "slot", "slot", "slot", "file", "rank", "promo", "passing.slot", "job", "idle", "end"]
    CAP, A, B, C, D, FILE, RANK, PROMO, PASS, JOB, WALK, END = range(12)
    R.patterns([([], [letters], [letters], []),
                ([], [letters], [], [(0, R.multiple({k: [k] + block for k in letters}))])], **top)
    any_end = {"end"} | (gaps - {"start"})
    follows = letters | gaps | {"cell"}
    R.patterns([([], [any_end], [follows], []), ([], [any_end], [], [(0, R.multiple({k: [k, "tail"] for k in any_end}))])], **top)

    # which file or rank was named to tell two pieces apart, as in Nbd2
    men = {f"key.{p}" for p in "KQRBN"}
    x, to = {"key.x"}, [ranks, files]
    rules = []
    for f in FILES:
        me, go = {f"key.{f}"}, [(0, R.single({"file": file_[f]}))]
        rules += [(to + [x, me], [{"file"}], [], go), (to + [x, ranks, me], [{"file"}], [], go),
                  (to + [me], [{"file"}], [], go), (to + [ranks, me], [{"file"}], [], go)]
    R.patterns(rules + [([], [{"file"}], [], [(0, R.single({"file": "file.any"}))])], flag=SKIP_MARK, **top)
    rules = []
    for r in RANKS:
        me, go = {f"key.{r}"}, [(0, R.single({"rank": rank_[r]}))]
        rules += [(to + [x, me], [{"rank"}], [], go), (to + [me], [{"rank"}], [], go)]
    R.patterns(rules + [([], [{"rank"}], [], [(0, R.single({"rank": "rank.any"}))])], flag=SKIP_MARK, **top)
    R.look(["promo"], [([promo[p]], R.single({"promo": want[p]})) for p in "QRBN"] + [(["cell"], R.single({"promo": want["Q"]}))], BOTH, **top)

    # where to, then what kind of move
    R.patterns([([{f"key.{r}"}, files], [{"job"}], [], [(0, R.single({"job": by_rank[r]}))]) for r in RANKS], flag=SKIP_MARK, **top)
    all_ranks = set(by_rank.values())
    R.patterns([([ranks, {f"key.{f}"}], [all_ranks], [], [(0, R.single({by_rank[r]: by_square[f + r] for r in RANKS}))]) for f in FILES], flag=SKIP_MARK, **top)
    squares, rules = set(by_square.values()), []
    for p in "KQRBN":
        me, go = {f"key.{p}"}, [(0, R.single({by_square[s]: f"J.{p}.{s}" for s in SQUARES}))]
        for between in ([], [x], [files], [ranks], [ranks, files], [x, files], [x, ranks], [x, ranks, files]):
            rules.append((to + between + [me, gaps], [squares], [], go))
    rules.append((to + [gaps], [squares], [], [(0, R.single({by_square[s]: f"J.P.{s}" for s in SQUARES}))]))
    rules += [(to + [x, {f"key.{f}"}, gaps], [squares], [], [(0, R.single({by_square[s]: f"J.x{f}.{s}" for s in SQUARES}))]) for f in FILES]
    # e2e4: many people write pawn moves like this
    rules += [(to + [ranks, {f"key.{f}"}, gaps], [squares], [],
               [(0, R.single({by_square[s]: f"J.P.{s}" if s[0] == f else f"J.x{f}.{s}" for s in SQUARES}))]) for f in FILES]
    R.patterns(rules, flag=SKIP_MARK, **top)
    oh, dash = {"key.O", "key.0"}, {"key.-"}
    R.patterns([([oh, dash, oh, gaps], [{"job"}], [], [(0, R.single({"job": "J.OK"}))]),
                ([oh, dash, oh, dash, oh, gaps], [{"job"}], [], [(0, R.single({"job": "J.OQ"}))])], flag=SKIP_MARK, **top)

    # half a move at the very end of the text: the player is reaching for a piece
    R.single({u: "job.no" for u in squares}, **top)        # names a square, but isn't a move
    unread = all_ranks | {"job"}
    rest = letters - marks - set(promo.values()) - {"key.~"}
    R.patterns([([], [unread], [{"idle"}, {"end"}, gaps | {"cell"}], [(0, R.single({u: "job.no" for u in unread}))])], **top)
    rules = []
    for n in range(6):
        for k in lift:
            first = {f"key.{k}"}
            rules.append(([rest] * n + [first, gaps], [unread], [], [(0, R.single({u: lift[k] for u in unread}))]))
        rules.append(([rest] * n + [oh, gaps], [unread], [], [(0, R.single({u: lift["K"] for u in unread}))]))
    R.patterns(rules, flag=SKIP_MARK, **top)
    R.single({u: "job.no" for u in unread}, **top)
    R.multiple({"start": ["start", "sides"] + back_tiles + [event(s, START.get(s, EMPTY)) for s in SQUARES] + ["home", "passing.none", turn[0]]}, **top)

    # ==== the machine: one rule book for White, one for Black =======================
    put = lambda s, m: R.single({"slot": event(s, m)})
    want_any, files_any, ranks_any = set(want.values()), set(file_.values()) | {"file.any"}, set(rank_.values()) | {"rank.any"}
    yes_jobs = {"job.yes"} | {f"job.yes.{f}" for f in FILES}
    castle_jobs = {f"job.castle.{k}": k for k in castled}
    events = {event(s, m) for s in SQUARES for m in [EMPTY] + MEN}
    squares_seen = {m: {} for m in [EMPTY] + MEN}
    for s in SQUARES:
        for m in squares_seen:
            ok = m != EMPTY and (m[1] != "P" or s[1] not in "18")
            squares_seen[m][f"see.{s}"] = f"{m}@{s}" if ok else "nil"
            squares_seen[m][f"seeshade.{s}"] = f"shade.{m}@{s}" if ok else "nil"
    seen = {m: R.single(a) for m, a in squares_seen.items()}

    def ahead(slot, distance, table):
        """Fill a slot depending on the job glyph `distance` places further on. table: {job: rule}"""
        numbers = {n: i for i, n in enumerate(sorted(set(table.values())), 1)}
        return R.class_rules([(slot, None, {}, {j: numbers[n] for j, n in table.items()},
                               {0: [([], [0] * (distance - 1) + [i], [(0, n)]) for n, i in numbers.items()]})])

    def runner(M):
        """{kind: (the states, a rule that takes one step)}"""
        become = {m: {} for m in squares_seen}
        for n, (kind, place, then, other) in M.states.items():
            if place in went:
                for m in become:
                    become[m][n] = then.get(m, other)
        become = {m: R.single(a) for m, a in become.items()}

        def answers(place, asking):
            def then(key):
                return R.single({n: M.states[n][2].get(key, M.states[n][3]) for n in asking})
            if place in went:       # a pinned man counts as something else in the way
                return [([event(place, m)], become[m]) for m in become] + [([pinned[place]], then(None))]
            if place == "passing":
                return [([passing[f]], then(f)) for f in FILES] + [(["passing.none"], then(None))]
            if place.startswith("king."):
                return [([event(s, place[-1] + "K")], then(s)) for s in SQUARES]
            c, side = place[-2:]
            r = "1" if c == "w" else "8"
            moved = [event(s, m) for s in ("e" + r, ("h" if side == "K" else "a") + r) for m in [EMPTY] + MEN]
            return [(["home"], then("yes")), (moved, then(None))]
        ask, mine = {"J": {}, "W": {}}, {}
        for n, (kind, place, *_) in M.states.items():
            mine.setdefault((kind, place), []).append(n)
        for (kind, place), asking in mine.items():
            n = R.look(asking, answers(place, asking), SKIP_BASE if kind == "J" else BOTH)
            ask[kind].update({a: n for a in asking})
        return {k: (set(ask[k]), R.goto(ask[k])) for k in "JW"}
    steps = {c: runner(M) for c, M in books.items()}
    many = lambda states_and_step: R.patterns([([], [states_and_step[0]], [], [(0, states_and_step[1])] * 8)])
    jobs = set().union(*(steps[c]["J"][0] for c in "wb"))

    def one_move(c):
        """Everything that happens to one typed move, by the rule book of the side whose turn it is."""
        M, enemy, cap = books[c], OTHER[c], "cap." + c
        F, found = M.found, set(M.found)
        run_job, run_walk = many(steps[c]["J"]), many(steps[c]["W"])
        last = lambda n: F[n][0] == "P" and F[n][2][1] in "18"
        leave = ahead({"slot"}, JOB - A, {n: put(F[n][1], EMPTY) for n in found})
        arrive = ahead({"slot"}, JOB - B, {n: put(F[n][2], c + F[n][0]) for n in found if not last(n)})
        goals = {f + ("8" if c == "w" else "1"): i for i, f in enumerate(FILES, 5)}
        crown = R.class_rules([({"slot"}, None, {}, {**{want[p]: i for i, p in enumerate("QRBN", 1)}, **{n: goals[F[n][2]] for n in found if last(n)}},
                                {0: [([], [0, 0, 0, 0, i, 0, j], [(0, put(k, c + p))]) for k, j in goals.items() for i, p in enumerate("QRBN", 1)]})])
        en_passant = [n for n in found if F[n][3] == "e"]
        pawn_gone = ahead({"slot"}, JOB - C, {n: put(F[n][2][0] + F[n][1][1], EMPTY) for n in en_passant})
        pawn_kept = ahead({"nil"}, JOB - CAP, {n: R.single({"nil": taken[enemy + "P"]}) for n in en_passant})

        # what stood on the target square?
        look_at = {s: R.look([cap], [([event(s, m)], R.single({cap: taken[m] if m[0] == enemy and m in taken else "nil"})) for m in squares_seen], BOTH) for s in SQUARES}
        capture = {f"J.{p}.{s}": look_at[s] for p in list("KQRBN") + ["x" + f for f in FILES] for s in SQUARES}
        note, no_note = ahead({cap}, JOB - CAP, capture), R.single({cap: "nil"})

        def other_than(notes, part):
            """Nbd2: a knight that isn't on the b file is not the one."""
            n = len(notes)
            retry = R.single({f: F[f][4] for f in found})
            only = set(notes.values()) | {"file.any" if "a" in notes else "rank.any"}
            before = {glyph: i for i, glyph in enumerate(notes.values(), 1)}
            return R.class_rules([(found, before, {f: part(F[f][1]) for f in found}, None,
                                   {i: [([k + 1], [], [(0, retry)]) for k in range(n) if k != i] for i in range(n)})], flag=SKIP_BASE, only=only)
        right_file, right_rank = other_than(file_, lambda s: FILES.index(s[0])), other_than(rank_, lambda s: RANKS.index(s[1]))

        # try it, then see whether the king is attacked. If he is, take it back and look for another piece.
        king_safe = R.single({"idle": "A"})
        begin = {f: king_safe for f in found} | {j: R.single({"idle": w}) for j, w in M.start.items()}
        numbers = {n: i for i, n in enumerate(sorted(set(begin.values())), 1)}
        send = R.class_rules([({"idle"}, {j: numbers[n] for j, n in begin.items()}, {}, None, {0: [([i], [], [(0, n)]) for n, i in numbers.items()]})])
        no = R.single({**{f: F[f][4] for f in found}, **{k: "job.no" for k in M.castles}})
        yes = R.single({**{f: F[f][5] for f in found}, **M.castles})
        judge = R.class_rules([(found | set(M.castles), None, {}, {"hit": 1, "safe": 2}, {0: [([], [1], [(0, no)]), ([], [2], [(0, yes)])]})])
        attempt = [(JOB, run_job)] * 4 + [(JOB, right_file), (JOB, right_rank), (A, leave), (B, arrive), (B, crown), (C, pawn_gone), (CAP, pawn_kept),
                   (WALK, send)] + [(WALK, run_walk)] * 5 + [(A, undo[0]), (B, undo[1]), (C, undo[2]), (JOB, judge), (WALK, rest_walk)]
        return cap, [(CAP, note), (CAP, no_note)] + attempt * 9 + finish
    wipe = R.single({e: "slot" for e in events})
    undo = [R.class_rules([(events, None, {}, {"hit": 1}, {0: [([], [0] * (WALK - i - 1) + [1], [(0, wipe)])]})]) for i in (A, B, C)]
    rest_walk = R.single({"hit": "idle", "safe": "idle"})

    rook = lambda k, i: (("h", "f") if k[1] == "K" else ("a", "d"))[i] + ("1" if k[0] == "w" else "8")
    king = lambda k: ("g" if k[1] == "K" else "c") + ("1" if k[0] == "w" else "8")
    home = lambda k: "e" + ("1" if k[0] == "w" else "8")
    finish = [(A, ahead({"slot"}, JOB - A, {j: put(home(k), EMPTY) for j, k in castle_jobs.items()})),
              (B, ahead({"slot"}, JOB - B, {j: put(king(k), k[0] + "K") for j, k in castle_jobs.items()})),
              (C, ahead({"slot"}, JOB - C, {j: put(rook(k, 0), EMPTY) for j, k in castle_jobs.items()})),
              (D, ahead({"slot"}, JOB - D, {j: put(rook(k, 1), k[0] + "R") for j, k in castle_jobs.items()})),
              (PROMO, ahead(want_any, JOB - PROMO, {j: R.single({w: castled[k] for w in want_any}) for j, k in castle_jobs.items()})),
              (PASS, ahead({"passing.slot"}, JOB - PASS, {**{j: R.single({"passing.slot": "passing.none"}) for j in list(castle_jobs) + ["job.yes"]},
                                                          **{f"job.yes.{f}": R.single({"passing.slot": passing[f]}) for f in FILES}}))]
    # remember where the piece came from and went, so it can be seen travelling
    finish.append((FILE, R.patterns([([{"slot"} | events, {"slot"} | events, events, {event(s, EMPTY)}], [files_any], [], [(0, R.single({f: came[s] for f in files_any}))]) for s in SQUARES])))
    finish.append((RANK, R.patterns([([set(came.values()), {"slot"} | events, {"slot"} | events, {event(s, m) for m in MEN}], [ranks_any], [],
                                      [(0, R.single({r: went[s] for r in ranks_any}))]) for s in SQUARES])))
    count = R.look(["end"], [([turn[n]], R.single({"end": turn[n + 1] if n + 1 < TURNS else turn[TURNS - CELLS]})) for n in range(TURNS)], BOTH)
    wrong = R.look(["end"], [([t for t in turn[n::CELLS]], R.single({"end": strike[n]})) for n in range(CELLS)], BOTH)
    ok_jobs = yes_jobs | set(castle_jobs)
    reach = set(lift.values())
    finish.append((WALK, R.single({"idle": "nil"})))        # walkers block the view: retire this one before counting
    finish.append((END, R.patterns([([{"nil"}, ok_jobs], [{"end"}], [], [(0, count)]),
                                    ([{"nil"}, reach], [{"end"}], [], [(0, R.single({"end": "nil"}))]),
                                    ([], [{"end"}], [], [(0, wrong)])])))
    nothing_taken = R.single({t: "nil" for t in taken.values()})
    finish.append((CAP, R.class_rules([(taken.values(), None, {}, {"job.no": 1}, {0: [([], [0] * (JOB - CAP - 1) + [1], [(0, nothing_taken)])]})])))
    finish += [(JOB, R.single({j: "nil" for j in jobs | set(settled_moves) | set(books["w"].castles) | ok_jobs | {"job.no"}}))]
    first_jobs = {n for n in jobs if n[:2] == "J."} | {"job.no"} | reach
    whose = R.look(["cap"], [(turn[i::2], R.single({"cap": f"cap.{c}"})) for i, c in enumerate("wb")], BOTH)
    rest = [{"slot"}, {"slot"}, {"slot"}, {"slot"}, files_any, ranks_any, want_any, {"passing.slot"}, first_jobs, {"idle"}, {"end"}]
    moves = [R.patterns([([], [{cap}] + rest, [], todo)]) for cap, todo in map(one_move, "wb")]
    R.patterns([([], [{"cap"}] + rest, [], [(0, whose)] + [(0, m) for m in moves])], **top)

    # ==== looking at the position that is left =======================================
    result = R.single({"hit": "nil", "safe": "escape"})          # what a walker's news means for a king looking for a way out
    tails = [([f"book.{c}"], R.patterns([([], [steps[c]["W"][0]], [], [(0, many(steps[c]["W"]))] * 8 + [(0, result)])])) for c in "wb"]
    walkers = steps["w"]["W"][0] | steps["b"]["W"][0]
    walk = lambda: R.look(walkers, tails, BOTH, **top)
    R.look(["tail"], [(turn[i::2], R.multiple({"tail": [f"book.{c}", "pins"] + [f"pin.{i}" for i in range(8)] + [f"chk.{i}" for i in range(16)] + ["tail2", "tail3"]}))
                      for i, c in enumerate("wb")], BOTH, **top)
    walk()
    R.multiple(expand, **top)
    walk()
    R.look(["tail2"], [(["check"], R.single({"tail2": "tail2.check"})), (["pins"], R.single({"tail2": "nil"}))], BOTH, **top)
    R.multiple({"tail2.check": [f"out.{i}" for i in range(8)] + ["mate"]}, **top)
    walk()
    R.look(["mate"], [(["escape"], R.single({"mate": "nil"})), (["pins"], None)], BOTH, **top)
    now = R.look(["mate"], [(turn[0::2], R.single({"mate": "mate.w"})), (turn[1::2], R.single({"mate": "mate.b"}))], BOTH)
    R.patterns([([{"check"}, {"check"}], [{"mate"}], [], [(0, now)])], flag=BOTH, only={"check"}, **top)
    R.look(["mate"], [(["help"], R.single({"mate": "nil"})), (["pins"], now)], BOTH, **top)

    # ==== setting out the picture ====================================================
    R.multiple({"tail3": [f"seeshade.{s}" for s in DRAWN_FROM_BACK] + [f"see.{s}" for s in DRAWN_FROM_BACK] + ["result"]}, **top)
    # squares fill themselves in, each by looking at its own square
    sights = R.goto({f"{k}.{s}": n for s in SQUARES for n in [R.look([f"see.{s}", f"seeshade.{s}"], [([event(s, m)], seen[m]) for m in seen], BOTH)] for k in ("see", "seeshade")})
    R.top["GSUB"].append(sights)
    settled = len(R.top["GSUB"])                    # these wait until the last piece has landed
    for c in "wb":
        fall = R.single({**{f"{c}K@{s}": f"fall.{s}.0" for s in SQUARES}, **{f"shade.{c}K@{s}": "nil" for s in SQUARES}})
        R.look([f"{c}K@{s}" for s in SQUARES] + [f"shade.{c}K@{s}" for s in SQUARES], [([f"mate.{c}"], fall)], BOTH, **top)
    walk()
    R.look(["result"], [([f"mate.{c}"], R.single({"result": f"result.{c}"})) for c in "wb"] + [(["pins"], R.single({"result": "nil"}))], BOTH, **top)
    R.after_landing = R.top["GSUB"][settled:]
    for c in "wb":
        mine = [m for m in taken if m[0] == c]
        R.look([taken[m] for m in mine], [(["home"], R.single({taken[m]: aside[m, 0] for m in mine}))] +
               [([aside[m, n] for m in mine], R.single({taken[m]: aside[m, min(14, n + 1)] for m in mine})) for n in range(15)], BOTH, **top)
    R.look(list(lift.values()), [(turn[i::2], R.single({lift[k]: lifted[c + k] for k in lift})) for i, c in enumerate("wb")], BOTH, **top)
    pages = {n: turn[n::CELLS] for n in range(1, CELLS)}
    R.look(["cell"], [([turn[0]], R.single({"cell": cell[0]})), (turn[CELLS::CELLS], R.single({"cell": "newsheet"}))] +
           [(pages[n], R.single({"cell": cell[n]})) for n in pages] + [([strike[n]], R.single({"cell": patch[n]})) for n in range(CELLS)], BOTH, **top)
    writes = {f"key.{c}": c for c in WRITTEN} | {promo[p]: p for p in promo} | {"key.0": "O", "key.9": "~", "key./": "~"}
    before = {"newsheet": 1}
    for n in range(CELLS):
        before |= {cell[n]: n + 1, patch[n]: n + 1} | {pen[c, n]: n + 1 for c in WRITTEN}
    R.class_rules([(set(writes), before, {}, None, {0: [([n + 1], [], [(0, R.single({k: pen[c, n] for k, c in writes.items()}))]) for n in range(CELLS)]})], **top)
    R.multiple({"newsheet": ["nil"] + sheet_tiles}, **top)
    R.wide = [R.multiple({"sides": side_tiles})]
    R.keys = keys
    R.names = dict(aside=aside, cell=cell, patch=patch, strike=strike, pen=pen, came=came, went=went, castled=castled, lifted=lifted, turn=turn)
    return R
