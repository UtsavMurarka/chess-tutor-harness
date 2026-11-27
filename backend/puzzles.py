"""Lichess puzzles: load the sample, pick one for the player, check their moves."""
import csv
import random
from pathlib import Path

import chess

CSV = Path("data/puzzles.csv")
RATING_STEP = 20
RATING_WINDOW = 100
RECORD_WINDOW = 10  # how many recent attempts the after-puzzle record counts
TEACHABLE_THEMES = {
    "fork", "pin", "skewer", "hangingPiece", "discoveredAttack", "doubleCheck",
    "backRankMate", "mateIn1", "mateIn2", "trappedPiece", "deflection", "attraction",
    "rookEndgame", "pawnEndgame",
}
# Why a puzzle was picked, shown before it starts. Never names the theme: that would give the answer away.
REASONS = {
    "weak": "Practice: a theme you've missed recently.",
    "onboarding": "Practice: an area you said you find hard.",
    "variety": "Variety: any theme, so it's not always your weak spots.",
}


def load(path):
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return [
            {
                "id": row["PuzzleId"],
                "fen": row["FEN"],
                "moves": row["Moves"].split(),
                "rating": int(row["Rating"]),
                "themes": row["Themes"].split(),
            }
            for row in csv.DictReader(f)
        ]


PUZZLES = load(CSV)


def pick(rating, weak_themes, want_weak):
    """A puzzle near the rating, and whether it was chosen for one of the weak themes."""
    if not PUZZLES:
        raise RuntimeError("No puzzles loaded: data/puzzles.csv is missing.")
    window = RATING_WINDOW
    near = []
    while not near:  # widen the window until something matches
        near = [p for p in PUZZLES if abs(p["rating"] - rating) <= window]
        window *= 2
    if want_weak and weak_themes:
        themed = [p for p in near if set(p["themes"]) & set(weak_themes)]
        if themed:
            return random.choice(themed), True
    return random.choice(near), False


def weak_themes(attempts, answers):
    """Teachable themes from the last 5 misses, or the onboarding answers if there are none.
    Also says where they came from: "weak" or "onboarding"."""
    themes = []
    misses = [a for a in attempts if not a["solved"]]
    for a in misses[-5:]:
        for t in a["themes"]:
            if t in TEACHABLE_THEMES and t not in themes:
                themes.append(t)
    if themes:
        return themes, "weak"
    return answers.get("weak_areas", []), "onboarding"


def before_text(kind, puzzle_rating, player_rating, color):
    return f"{REASONS[kind]} Rated {puzzle_rating} (you: {player_rating}). You play {color.capitalize()}."


def after_text(themes, attempts):
    """The puzzle's themes, plus the player's recent record on the teachable ones."""
    recent = attempts[-RECORD_WINDOW:]
    records = []
    for t in themes:
        if t in TEACHABLE_THEMES:
            missed = sum(1 for a in recent if t in a["themes"] and not a["solved"])
            solved = sum(1 for a in recent if t in a["themes"] and a["solved"])
            records.append(f"{t} {missed} missed, {solved} solved")
    text = f"Themes: {', '.join(themes)}."
    if records:
        text += f" Your last {len(recent)} puzzles: {'; '.join(records)}."
    return text


def start(p):
    """The puzzle's FEN is before the opponent's move, so play that move first."""
    board = chess.Board(p["fen"])
    board.push_uci(p["moves"][0])
    color = "white" if board.turn == chess.WHITE else "black"
    return {"puzzle": p, "board": board, "step": 1, "color": color}


def check(state, uci):
    board, moves = state["board"], state["puzzle"]["moves"]
    move = chess.Move.from_uci(uci)  # raises ValueError if malformed
    if move not in board.legal_moves:
        raise ValueError(f"Illegal move {uci}")

    after = board.copy()
    after.push(move)
    expected = chess.Move.from_uci(moves[state["step"]])
    if move != expected and not after.is_checkmate():  # any mate counts, like on Lichess
        return "wrong"

    board.push(move)
    state["step"] += 1
    if state["step"] >= len(moves) or board.is_checkmate():
        return "solved"
    board.push_uci(moves[state["step"]])  # the opponent's reply
    state["step"] += 1
    return "continue"


def solution_san(state):
    board = state["board"].copy()
    line = []
    for uci in state["puzzle"]["moves"][state["step"]:]:
        move = chess.Move.from_uci(uci)
        line.append(board.san(move))
        board.push(move)
    return line
