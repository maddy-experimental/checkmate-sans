"""Shapes text with the font through HarfBuzz (what Chrome and LibreOffice use) and reads the picture back."""
import re
from pathlib import Path
import uharfbuzz as hb

ROOT = Path(__file__).parent.parent


class Reader:
    def __init__(self, path=ROOT / "test/plain.ttf"):
        self.font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def glyphs(self, text):
        b = hb.Buffer(); b.add_str(text); b.guess_segment_properties()
        hb.shape(self.font, b)
        return [self.font.glyph_to_string(i.codepoint) for i in b.glyph_infos]

    def read(self, text):
        """-> (board {square: man}, mated colour or None, crossed out?, lifted men, taken men)"""
        board, mate, lifted, taken, strike = {}, None, None, [], False
        for g in self.glyphs(text):
            if m := re.fullmatch(r"([wb][KQRBNP])@(..)", g):
                board[m[2]] = m[1]
            elif m := re.fullmatch(r"([wb]K)\.(\w+)@(..)", g):
                board[m[3]] = m[1]; mate = m[1][0]
            elif m := re.fullmatch(r"([wb][QRBNP])\.aside\.(\d+)", g):
                taken.append(m[1])
            elif g.startswith("lift."):
                lifted = g[5:]
            elif g.startswith("strike."):
                strike = True
            elif g.startswith("patch.") or g.startswith("turn."):
                strike = strike and not g.startswith("patch.")
        return board, mate, strike, lifted, taken


def fen_board(board):
    import chess
    return {chess.square_name(s): ("w" if p.color else "b") + p.symbol().upper() for s, p in board.piece_map().items()}


def show(b):
    return "\n".join(" ".join(b.get(f + r, "..") for f in "abcdefgh") for r in "87654321")
