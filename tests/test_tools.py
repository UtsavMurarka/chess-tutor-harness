import json
import shutil

import chess
import pytest

from backend import engine, memory, tools
from tests.fixtures import PUZZLE

needs_stockfish = pytest.mark.skipif(shutil.which(engine.STOCKFISH) is None, reason="needs stockfish")


def test_unknown_tool():
    assert "Unknown tool" in tools.run_tool("nope", "{}")["error"]


def test_bad_json():
    assert tools.run_tool("save_note", "{not json")["error"] == "Arguments were not valid JSON."


def test_wrong_argument_name_is_a_result_not_a_crash():
    assert "error" in tools.run_tool("save_note", '{"note": "x"}')


def test_bad_fen():
    assert "Invalid FEN" in tools.run_tool("analyse_position", '{"fen": "garbage"}')["error"]


def test_illegal_move_error_lists_legal_moves():
    err = tools.run_tool("evaluate_move", json.dumps({"fen": PUZZLE, "move": "Qa8"}))["error"]
    assert "not legal" in err and "Rd8" in err


def test_other_notations_are_accepted():  # Review Focus 1
    b = chess.Board(PUZZLE)
    assert tools.parse_move(b, "Qxf2") == b.parse_san("Qxf2+")
    assert tools.parse_move(b, "f8d8") == b.parse_san("Rd8")


def test_show_board_plays_moves():
    r = tools.show_board(PUZZLE, ["Rd8"])
    assert r["moves_played"] == ["Rd8"] and r["fen"].startswith("3r2k1/")


def test_save_note_writes_memory():
    r = tools.run_tool("save_note", '{"text": "misses back-rank threats"}')
    assert r["saved"] is True and memory.read("notes", [])[0]["text"] == "misses back-rank threats"


def test_schemas_match_functions():
    assert [s["function"]["name"] for s in tools.SCHEMAS] == list(tools.FUNCTIONS)


@needs_stockfish
def test_evaluate_move_tool():
    r = tools.run_tool("evaluate_move", json.dumps({"fen": PUZZLE, "move": "Qxf2+"}))
    assert r["verdict"] == "blunder"


def test_show_board_accepts_moves_as_one_string():  # final review: Important 2
    assert tools.show_board(PUZZLE, "Rd8 Qxd8+")["moves_played"] == ["Rd8", "Qxd8+"]
