"""Puzzles and positions shared by several test files."""

# Lichess puzzle 0000D. After the opponent's Qd6 it's Black to move, and the solution is Rd8 Qxd8+ Bxd8.
P0000D = {
    "id": "0000D",
    "fen": "5rk1/1p3ppp/pq3b2/8/8/1P1Q1N2/P4PPP/3R2K1 w - - 2 27",
    "moves": ["d3d6", "f8d8", "d6d8", "f6d8"],
    "rating": 1433,
    "themes": ["advantage", "endgame", "short"],
}

# After ...h6, White mates with Rd8# (the expected move) or Re8# (also accepted).
TWO_MATES = {
    "id": "m",
    "fen": "k7/7p/1K6/8/8/8/8/3RR3 b - - 0 1",
    "moves": ["h7h6", "d1d8"],
    "rating": 900,
    "themes": ["mateIn1"],
}

# The position the player sees in puzzle 0000D.
PUZZLE = "5rk1/1p3ppp/pq1Q1b2/8/8/1P3N2/P4PPP/3R2K1 b - - 3 27"
