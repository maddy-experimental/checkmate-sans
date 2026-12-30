"""Compares the font with python-chess.

python test/play.py random 300 SEED     random legal games, checked at several points
python test/play.py illegal 300 SEED    moves that look right but aren't allowed must be crossed out
python test/play.py mates 300 SEED      random games played until mate, plus the position one move earlier
python test/play.py real FILE.pgn.zst N OF PART    games from database.lichess.org
"""
import io, random, sys, time
import chess, chess.pgn
from reader import Reader, fen_board

R = Reader()
UNICODE = {}


def text(sans, numbers=True):
    return " ".join((f"{i // 2 + 1}. " if numbers and i % 2 == 0 else "") + s for i, s in enumerate(sans))


def check(sans, board, taken=None):
    got, mate, wrong, lifted, off = R.read(text(sans) or " ")
    want = "wb"[not board.turn] if board.is_checkmate() else None
    ok = got == fen_board(board) and mate == want and not wrong and lifted is None
    if ok and taken is not None:
        ok = sorted(off) == sorted(taken)
    return ok


def play(rng, limit, bare=False):
    """bare: leave out + and #, so the font gets no hints"""
    b, sans, taken = chess.Board(), [], []
    while not b.is_game_over(claim_draw=False) and len(sans) < limit:
        moves = list(b.legal_moves)
        special = [m for m in moves if b.is_castling(m) or b.is_en_passant(m) or m.promotion]
        m = rng.choice(special) if special and rng.random() < .35 else rng.choice(moves)
        s = b.san(m)
        if b.is_capture(m):
            sq = m.to_square if not b.is_en_passant(m) else chess.square(chess.square_file(m.to_square), chess.square_rank(m.from_square))
            p = b.piece_at(sq); taken.append("bw"[p.color] + p.symbol().upper())
        sans.append(s.rstrip("+#") if bare else s); b.push(m)
    return b, sans, taken


def main():
    kind, n = sys.argv[1], int(sys.argv[2]) if sys.argv[1] != "real" else 0
    bad, done, t = [], 0, time.time()
    if kind == "real":
        import zstandard
        path, limit, of, part = sys.argv[2], *map(int, sys.argv[3:6])
        f = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(open(path, "rb")), encoding="utf-8")
        for i in range(limit):
            if i % of != part:
                if not chess.pgn.skip_game(f): break
                continue
            game = chess.pgn.read_game(f)
            if game is None: break
            b, sans = game.board(), []
            for m in game.mainline_moves():
                sans.append(b.san(m).rstrip("+#")); b.push(m)
            done += 1
            if not check(sans, b): bad.append(text(sans))
    else:
        rng = random.Random(int(sys.argv[3]))
        while done < n:
            if kind == "random":
                b, sans, taken = play(rng, rng.choice((8, 30, 80, 160)), bare=True)
                done += 1
                if not check(sans, b, taken): bad.append(text(sans))
            elif kind == "mates":
                b, sans, _ = play(rng, 300, bare=True)
                if not b.is_checkmate(): continue
                done += 1
                if not check(sans, b): bad.append("MATE " + text(sans))
                b.pop()
                if not check(sans[:-1], b): bad.append("BEFORE " + text(sans[:-1]))
            elif kind == "illegal":
                b, sans, _ = play(rng, rng.randrange(0, 60), bare=True)
                if b.is_game_over(): continue
                s = rng.choice("KQRBN,") + rng.choice("abcdefgh") + rng.choice("12345678")
                s = rng.choice(("O-O", "O-O-O", s, s, s, s)).strip(",")
                try:
                    b.parse_san(s); continue
                except chess.AmbiguousMoveError:
                    continue
                except ValueError:
                    pass
                done += 1
                got, mate, wrong, *_ = R.read(text(sans + [s]))
                if got != fen_board(b) or not wrong: bad.append(text(sans + [s]))
    print(f"{kind}: {done - len(bad)} of {done} right, {time.time() - t:.0f} s")
    for b in bad[:3]: print("  wrong:", b)


main()
