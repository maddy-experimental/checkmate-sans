# Checkmate Sans

A font that plays out chess games using no code, only the font file. Type the moves in any text editor and the letters turn into the board.

[![A chess table photographed from White's side: the finished game from Paris 1858 on the board, its moves in ink on the score sheet](screenshot.png)](recordings/demo/full-run-start-to-finish.mp4)
**[▶ Watch the demo](recordings/demo/full-run-start-to-finish.mp4)** (1:24)

`CheckmateSans.ttf` is an ordinary font file. The board, the pieces, the handwriting and the rules of chess are all inside it. The picture above is one line of text: `e4 e5 Nf3 d6 d4 Bg4 …`

## What it does

- Type the first letter of a move and every piece you could mean lifts off the board. Finish the move and the right one goes to its new square.
- Every move is written on the score sheet, by hand.
- `Nf3`, `nf3`, `1. Nf3`, `e2e4` and `0-0` all work, so games copied from elsewhere mostly paste straight in.
- A move that isn't allowed is crossed out in red pencil, and the board stays as it was. The font checks everything: pins, checks, castling rights, en passant, promotion.
- It notices checkmate by itself (you don't need to type `#`), lays the king down and writes the result.
- Captured men line up beside the board.
- "Take the font off" on the page shows the same text field with an ordinary font.

## Run it

**In a browser** (Chrome or Edge):

```
git clone https://github.com/maddy-experimental/checkmate-sans
cd checkmate-sans/web
python3 -m http.server 8000
```

Open http://localhost:8000 and type `e4 e5 Nf3`, or press one of the old games.

**In a text editor**: install `web/CheckmateSans.ttf`, choose Checkmate Sans at about 88 pt, turn spell-check off, and type. It has been tried in GNOME Text Editor and LibreOffice on Linux. Each line of text is its own table.

**In TextEdit on a Mac**: install `web/CheckmateSansMac.ttf` instead and choose Checkmate Sans Mac at 88 pt, or 60 pt in a smaller window. In Edit > Spelling and Grammar, turn off Check Spelling While Typing and Correct Spelling Automatically. It is the same font with a few differences: the pictures are stored in Apple's format (`sbix`), the text is as wide as the board, because TextEdit cuts a line off at its width, and the changes Word needs are in it too.

**In Word on the web, in Chrome on a Mac**: use the same `web/CheckmateSansMac.ttf`. Type a space in an ordinary font and press the left arrow, so the end of the line doesn't draw a second board. Then type Checkmate Sans Mac in the font box, set the size to 48 and type. Word makes the first letter a capital, and the font reads `E4` as `e4`. `B4` is still read as a bishop, so a game that starts with `b4` or `b3` needs that letter changed back.

## How the hard part works

A font can hold small replacement rules, meant for things like joining `f` and `i` into one shape. A rule says "when you see these glyphs side by side, swap this one for that one". A font has nowhere to store anything between rules, so the text itself is the memory. The font first turns every typed character into a row of invisible glyphs, one for each question that has to be answered: which piece is meant, where could it have come from, is anything in the way, is the king safe afterwards. Each answer is a swap, and the next rule reads that answer from the glyph to its left. A square remembers who stands on it by looking back along the line for the last glyph that says something about that square. There are about 12,700 of these invisible note glyphs and 2,600 groups of rules.

To find checkmate, the font tries every reply the other side has. If each one leaves the king in check, the king falls.

Everything you see is also a glyph. Each piece was rendered in Blender on each of the 64 squares, with its own shadow, and stored as a small colour picture. The rules choose which pictures to show, and the font's kerning table puts them in place.

Movement is a flip book. The font has 23 optional features, `mv01` to `mv23`, and each one kerns the last piece a little further along its way. The page switches them on one after another. That and typing out the old games is all its script does; a text editor shows the same game, with the pieces simply arriving.

Some versions of HarfBuzz, the library Chrome uses to lay out text, have a bug that mixes up glyph 32,768 + *n* with glyph *n*. The first version had 49,000 glyphs and half the men disappeared. Writing the rules once for "the side to move" instead of once per colour brought it down to 25,763.

### Checked against a real chess program

`test/play.py` feeds games to the font and compares the result with python-chess, in two versions of HarfBuzz: real games from Lichess, random games, games that end in mate, and illegal moves. 11,300 games and positions in the last round, all correct (real games 6,000, random 2,000, mates 300, illegal moves 3,000).

## What's different from the other chess fonts

Several chess fonts came out this year, and [Movetype](https://github.com/abdulashahbaz/movetype) had the same starting idea a few days earlier: type the moves, see the board. This one was changed so it isn't a second copy:

- **It knows the rules.** Movetype's README says "it is not a referee", and it will play an illegal move. This font refuses one, and finds mate.
- **It reacts to every letter,** not only to finished moves, and the pieces travel.
- **The text becomes a whole table,** rendered to look like a photograph, with a clock, a cup and a score sheet that fills up. The others draw a flat diagram.

## What doesn't work yet

- Firefox doesn't show colour pictures in web fonts, so it shows nothing there. Safari and Windows haven't been tried.
- Text editors with spell-check on cut the line in pieces, and the board breaks. Turn it off.
- Draws aren't recognised: stalemate just stops, and the font won't write ½–½.
- The game always starts from the usual position.
- After 24 moves the score sheet is swapped for a continuation page.
- The font is 26 MB, because all the pictures are in it.

## Three ways to take it further

1. A name on the sheet: type `Morphy - Duke` before the moves and have the font write it on the White and Black lines.
2. The clock. The hands could move on with every move, since the font already counts them.
3. Other tables: a park bench, a café at night. The rules stay the same, only the pictures change.

## Build it yourself

```
pip install -r requirements.txt
python src/build.py              # rules + pictures.zip -> web/CheckmateSans.ttf, about 20 seconds
python src/build.py --mac        # the same for TextEdit -> web/CheckmateSansMac.ttf
python src/build.py --plain && python test/play.py random 300 1
```

`scene/` has the Blender scripts that build the table and render the pieces. They need the Poly Haven models below. You only need them to change the pictures.

## Inspired by

- [Shellvetica](https://news.ycombinator.com/item?id=51025885), a font that is a terminal, and the wave of fonts that are secretly programs
- [Movetype](https://github.com/abdulashahbaz/movetype), [Chess Mono](https://github.com/aarohmankad/chess-mono), [FENwright](https://github.com/philatype/fenwright) and [Chess.ttf](https://github.com/Omer-Kilinc/chess-ttf)
- Press photos of Botvinnik and Tal, Moscow 1960, and the paper score sheets of the time

## Sources

| What | From | Licence |
|---|---|---|
| Chess set, tea set, books, spectacles, table and wood surfaces, room light | [Poly Haven](https://polyhaven.com): `chess_set`, `tea_set_01`, `book_encyclopedia_set_01`, `round_spectacles`, `wood_table_worn`, `fine_grained_wood`, `rosewood_veneer1`, `dark_wood`, `reading_room` | CC0 |
| Handwriting | [Nothing You Could Do](https://fonts.google.com/specimen/Nothing+You+Could+Do) by Kimberly Geswein | SIL Open Font License |
| Printed text | [Old Standard](https://fonts.google.com/specimen/Old+Standard+TT) by Alexey Kryukov | SIL Open Font License |
| Test games (not included) | [Lichess database](https://database.lichess.org) | CC0 |

The board, clock and score sheet were made for this project in Blender.
