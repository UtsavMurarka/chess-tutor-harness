"""Stockfish wrapper: a full-strength analyst behind the tutor's tools."""
import functools
import os
import threading

import chess
import chess.engine

STOCKFISH = os.environ.get("STOCKFISH_PATH", "stockfish")
LINE_PLIES = 6            # how many half-moves of a line to show
TOOL_TIME = 0.3           # seconds of thinking per position
THRESHOLDS = [(0.30, "blunder"), (0.20, "mistake"), (0.10, "inaccuracy")]  # drop in winning chance
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
LOCK = threading.Lock()  # one Stockfish answers one question at a time, and two tutor sessions can overlap


@functools.cache
def analyst():
    return chess.engine.SimpleEngine.popen_uci(STOCKFISH)


def close():
    """Quit Stockfish if it was started. Without this, Python waits for it forever on exit."""
    if analyst.cache_info().currsize:
        analyst().quit()
        analyst.cache_clear()


def analyse(board):
    """Winning chance (0-1) for the side to move, and the engine's best line."""
    if board.is_checkmate():
        return 0.0, []
    if board.is_game_over():
        return 0.5, []
    with LOCK:
        info = analyst().analyse(board, chess.engine.Limit(time=TOOL_TIME))
    chance = info["score"].pov(board.turn).wdl().expectation()
    return chance, info.get("pv", [])[:LINE_PLIES]


def san_line(board, moves):
    board = board.copy()
    line = []
    for move in moves:
        line.append(board.san(move))
        board.push(move)
    return line


def material(board, color):
    """Piece values for `color` minus the other side's: -3 means a knight or bishop down."""
    return sum(
        value * (len(board.pieces(piece, color)) - len(board.pieces(piece, not color)))
        for piece, value in VALUES.items()
    )


def material_after(board, moves, color):
    board = board.copy()
    for move in moves:
        board.push(move)
    return material(board, color)


def verdict(drop):
    for threshold, name in THRESHOLDS:
        if drop >= threshold:
            return name
    return "fine"


def color_name(color):
    return "white" if color == chess.WHITE else "black"


def evaluate(board, move):
    """How good is `move`? Everything is from the mover's point of view."""
    mover = board.turn
    before, best = analyse(board)
    after_board = board.copy()
    after_board.push(move)
    opponent_chance, reply = analyse(after_board)
    after = 1 - opponent_chance
    return {
        "move": board.san(move),
        "mover": color_name(mover),
        "win_chance_before": round(before, 2),
        "win_chance_after": round(after, 2),
        "verdict": verdict(before - after),
        "best_move": board.san(best[0]) if best else None,
        "best_line": san_line(board, best),
        "material_after_best_line": material_after(board, best, mover),
        "reply_line": san_line(after_board, reply),
        "material_after_reply_line": material_after(after_board, reply, mover),
        "fen_after": after_board.fen(),
    }


def position(board):
    """What's going on in this position? Material is from the side to move's point of view."""
    side = board.turn
    chance, line = analyse(board)
    return {
        "side_to_move": color_name(side),
        "win_chance": {color_name(side): round(chance, 2), color_name(not side): round(1 - chance, 2)},
        "best_move": board.san(line[0]) if line else None,
        "best_line": san_line(board, line),
        "material_now": material(board, side),
        "material_after_line": material_after(board, line, side),
    }
