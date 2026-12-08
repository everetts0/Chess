"""Built-in puzzles. 'solution' is a space-separated UCI line: your move,
the opponent's reply, your move, ...  Add more entries to grow the trainer."""

PUZZLES = [
    {"title": "Back-rank mate", "goal": "Mate in 1.",
     "fen": "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1", "solution": "a1a8"},
    {"title": "Scholar's mate", "goal": "Mate in 1.",
     "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
     "solution": "h5f7"},
    {"title": "Smothered mate", "goal": "Mate in 1.",
     "fen": "6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1", "solution": "g5f7"},
    {"title": "Punish the opening blunder", "goal": "Mate in 1.",
     "fen": "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2",
     "solution": "d8h4"},
    {"title": "Queen supported by king", "goal": "Mate in 1.",
     "fen": "7k/5K2/8/8/8/8/8/6Q1 w - - 0 1", "solution": "g1g7"},
    {"title": "Rook and king", "goal": "Mate in 1.",
     "fen": "k7/8/1K6/8/8/8/8/7R w - - 0 1", "solution": "h1h8"},
]
