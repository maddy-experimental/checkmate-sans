"""python test/show.py "1. e4 e5 2. Nf3"   what the font thinks the board looks like"""
import sys
from reader import Reader, show
board, mate, wrong, lifted, taken = Reader().read(sys.argv[1])
print("\n" + show(board) + "\n")
print("mate" if mate else "crossed out" if wrong else "", "lifted: " + lifted if lifted else "", "taken: " + " ".join(taken) if taken else "")
