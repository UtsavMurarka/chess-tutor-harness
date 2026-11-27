"""The tutor's tools: the schemas the model sees, and the Python functions behind them."""
import json

import chess

from backend import engine, memory

FEN = {"type": "string", "description": "FEN copied exactly from the prompt or a tool result"}

SCHEMAS = [
    {"type": "function", "function": {
        "name": "analyse_position",
        "description": "Ask Stockfish about a position. Returns who is to move, each side's "
                       "winning chance (0-1), the best move and best line in SAN, and the material "
                       "balance now and at the end of that line. Call it before you describe a position.",
        "parameters": {"type": "object", "properties": {"fen": FEN}, "required": ["fen"]},
    }},
    {"type": "function", "function": {
        "name": "evaluate_move",
        "description": "Ask Stockfish how good one move is. Returns the mover's winning chance "
                       "before and after, a verdict (fine / inaccuracy / mistake / blunder), the best "
                       "move instead and its line, the opponent's best line after the move, the material "
                       "at the end of each line (from the mover's side: -3 means a knight or bishop down), "
                       "and fen_after, which you can pass to another tool.",
        "parameters": {"type": "object", "properties": {
            "fen": FEN,
            "move": {"type": "string", "description": "Move in SAN, e.g. Nxe5"},
        }, "required": ["fen", "move"]},
    }},
    {"type": "function", "function": {
        "name": "show_board",
        "description": "Show a position on the player's board, optionally after playing moves "
                       "from it. Call it before explaining a position so the player can see it.",
        "parameters": {"type": "object", "properties": {
            "fen": FEN,
            "moves": {"type": "array", "items": {"type": "string"}, "description": "Moves in SAN to play first"},
        }, "required": ["fen"]},
    }},
    {"type": "function", "function": {
        "name": "save_note",
        "description": "Save one short, lasting observation about the player (a habit or a weak "
                       "area, not a single move). It appears in your future sessions.",
        "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
    }},
]


def parse_fen(fen):
    try:
        board = chess.Board(fen)
    except ValueError:
        board = None
    if board is None or not board.is_valid():
        raise ValueError(f"Invalid FEN '{fen}'. Copy a FEN from the prompt or a tool result.")
    return board


def parse_move(board, san):
    try:
        return board.parse_san(san)
    except ValueError:
        legal = ", ".join(board.san(m) for m in board.legal_moves)
        raise ValueError(f"'{san}' is not legal here. Legal moves: {legal}")


def analyse_position(fen):
    return engine.position(parse_fen(fen))


def evaluate_move(fen, move):
    board = parse_fen(fen)
    return engine.evaluate(board, parse_move(board, move))


def show_board(fen, moves=None):
    board = parse_fen(fen)
    if isinstance(moves, str):  # models sometimes send "Rd8 Qxd8+" instead of a list
        moves = moves.split()
    played = []
    for san in moves or []:
        move = parse_move(board, san)
        played.append(board.san(move))
        board.push(move)
    return {"fen": board.fen(), "moves_played": played}


def save_note(text):
    return {"saved": True, "id": memory.append("notes", {"text": text})["id"]}


FUNCTIONS = {
    "analyse_position": analyse_position,
    "evaluate_move": evaluate_move,
    "show_board": show_board,
    "save_note": save_note,
}


def run_tool(name, arguments):
    """Run one tool call. Errors come back as results, so the model can read them and recover."""
    if name not in FUNCTIONS:
        return {"error": f"Unknown tool '{name}'. Tools: {', '.join(FUNCTIONS)}"}
    try:
        args = json.loads(arguments or "{}")
        return FUNCTIONS[name](**args)
    except json.JSONDecodeError:
        return {"error": "Arguments were not valid JSON."}
    except Exception as e:
        return {"error": str(e)}
