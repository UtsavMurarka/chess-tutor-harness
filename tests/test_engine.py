import shutil
import threading
import time

import chess
import pytest

from backend import engine
from tests.fixtures import PUZZLE

needs_stockfish = pytest.mark.skipif(shutil.which(engine.STOCKFISH) is None, reason="needs stockfish")

FOOLS = chess.Board()
for san in ["f3", "e5", "g4"]:
    FOOLS.push_san(san)


def test_verdict_thresholds():
    assert [engine.verdict(d) for d in (0.05, 0.10, 0.25, 0.30)] == \
           ["fine", "inaccuracy", "mistake", "blunder"]


def test_material_from_each_side():
    b = chess.Board("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1")
    assert engine.material(b, chess.WHITE) == -9 and engine.material(b, chess.BLACK) == 9


@needs_stockfish
def test_evaluate_blunder():
    b = chess.Board(PUZZLE)
    r = engine.evaluate(b, b.parse_san("Qxf2+"))
    assert r["verdict"] == "blunder" and r["reply_line"][0] == "Kxf2" and r["best_move"] == "Rd8"
    assert r["mover"] == "black" and chess.Board(r["fen_after"]).turn == chess.WHITE


@needs_stockfish
def test_evaluate_mating_move_needs_no_engine_lines():  # Review Focus 2
    r = engine.evaluate(FOOLS, FOOLS.parse_san("Qh4#"))
    assert r["win_chance_after"] == 1.0 and r["reply_line"] == [] and r["verdict"] == "fine"


@needs_stockfish
def test_close_quits_started_engines():
    engine.analyst()
    engine.close()
    assert engine.analyst.cache_info().currsize == 0


@needs_stockfish
def test_two_sessions_can_ask_stockfish_at_once():  # final review: Important 1
    seconds = []

    def ask():
        start = time.monotonic()
        engine.analyse(chess.Board(PUZZLE))
        seconds.append(time.monotonic() - start)

    threads = [threading.Thread(target=ask) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert min(seconds) >= engine.TOOL_TIME * 0.8  # a cancelled search comes back almost at once
