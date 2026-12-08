CHESS TRAINER  v2.0
===================

MODES  (left menu)
  Play      Play the computer, 3 levels, no help.
  Coach     Play the computer WITH a coach:
              - grades every move you make (Best / Excellent / Good / Inaccuracy /
                Mistake / Blunder) and explains why
              - explains each move the computer plays and warns you about pieces
                you have left under attack
              - "Ask coach" draws an arrow to a good move and says why
              - live evaluation bar beside the board
              - Undo lets you take back a mistake and try again
              - opening tips (center, development, castling)
  Openings  Learn 12 popular openings (Italian, Ruy Lopez, Scotch, Queen's Gambit,
            London, English; as Black: Sicilian Najdorf, French, Caro-Kann,
            Scandinavian, King's Indian, Slav).
              Learn = arrow shows each move + why it is played
              Quiz  = recall the moves yourself (Hint if stuck)
            When a line is finished press "Play on" to continue against the Coach.
  Puzzles   Find the winning move (6 starter puzzles, hints, retry, next).

FULL SCREEN
  Press F11 (or the button bottom-left). Esc leaves full screen.
  The board resizes to fill the window.

TRY IT WITHOUT BUILDING (Python 3.10+ from python.org, no extra packages):
    py main.py

BUILD THE .EXE  (no admin rights needed)
  1. Install Python from python.org -> "Install for current user".
  2. Double-click build.bat
  3. You get dist\ChessTrainer\ChessTrainer.exe and ChessTrainer-v2-win64.zip

CHECK THE LOGIC (optional):
    py tests\test_engine.py
    py tests\test_logic.py

DISTRIBUTING ONLINE
  Upload ChessTrainer-v2-win64.zip to GitHub Releases, itch.io or your own site.
  Unsigned exes may show a Windows SmartScreen "unknown publisher" warning
  (More info -> Run anyway). A code-signing certificate removes it.

ADDING CONTENT
  chess_trainer/openings.py   add an opening: name, side, idea, moves (SAN + note)
  chess_trainer/puzzles.py    add a puzzle: FEN + solution moves in UCI
  chess_trainer/coach.py      wording and grading thresholds of the coach
  chess_trainer/ui.py         colours (top of file) and widgets
