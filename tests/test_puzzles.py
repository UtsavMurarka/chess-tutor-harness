import pytest

from backend import puzzles
from tests.fixtures import P0000D, PUZZLE, TWO_MATES


def test_start_applies_first_move_and_sets_color():
    s = puzzles.start(P0000D)
    assert s["board"].fen() == PUZZLE
    assert s["color"] == "black" and s["step"] == 1


def test_correct_line_is_solved():
    s = puzzles.start(P0000D)
    assert puzzles.check(s, "f8d8") == "continue"
    assert puzzles.check(s, "f6d8") == "solved"


def test_wrong_move_does_not_change_board():
    s = puzzles.start(P0000D)
    before = s["board"].fen()
    assert puzzles.check(s, "b6f2") == "wrong" and s["board"].fen() == before
    assert puzzles.solution_san(s) == ["Rd8", "Qxd8+", "Bxd8"]


def test_any_mating_move_counts():
    assert puzzles.check(puzzles.start(TWO_MATES), "e1e8") == "solved"


def test_illegal_move_raises():
    with pytest.raises(ValueError):
        puzzles.check(puzzles.start(P0000D), "a1a8")


def test_pick_widens_window(monkeypatch):  # Review Focus 5 (MVP)
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    assert puzzles.pick(3000, [], False) == (P0000D, False)


def test_pick_prefers_weak_theme(monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D, {**TWO_MATES, "rating": 1433}])
    p, themed = puzzles.pick(1433, ["mateIn1"], True)
    assert p["id"] == "m" and themed


def test_pick_without_weak_match_is_variety(monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    assert puzzles.pick(1433, ["pin"], True) == (P0000D, False)


def test_pick_without_file_raises_clear_error(monkeypatch):  # Review Focus 5
    monkeypatch.setattr(puzzles, "PUZZLES", [])
    with pytest.raises(RuntimeError, match="data/puzzles.csv"):
        puzzles.pick(1400, [], False)


def test_weak_themes_come_from_misses_only():
    attempts = [{"solved": False, "themes": ["fork", "short"]}, {"solved": True, "themes": ["pin"]}]
    assert puzzles.weak_themes(attempts, {"weak_areas": ["skewer"]}) == (["fork"], "weak")
    solved_only = [{"solved": True, "themes": ["pin"]}]
    assert puzzles.weak_themes(solved_only, {"weak_areas": ["skewer"]}) == (["skewer"], "onboarding")


def test_weak_themes_use_last_five_misses():
    attempts = [{"solved": False, "themes": ["fork"]}] + [{"solved": False, "themes": ["pin"]}] * 5
    assert puzzles.weak_themes(attempts, {}) == (["pin"], "weak")


def test_before_text():
    assert puzzles.before_text("weak", 1420, 1400, "black") == \
        "Practice: a theme you've missed recently. Rated 1420 (you: 1400). You play Black."
    assert puzzles.before_text("variety", 900, 1000, "white").startswith("Variety: any theme")


def test_after_text_counts_teachable_themes():
    attempts = [{"solved": False, "themes": ["fork"]}, {"solved": True, "themes": ["fork", "short"]},
                {"solved": False, "themes": ["fork"]}]
    assert puzzles.after_text(["fork", "short"], attempts) == \
        "Themes: fork, short. Your last 3 puzzles: fork 2 missed, 1 solved."
    assert puzzles.after_text(["short"], attempts) == "Themes: short."


def test_after_text_uses_last_ten():
    attempts = [{"solved": False, "themes": ["fork"]}] * 2 + [{"solved": True, "themes": ["fork"]}] * 10
    assert puzzles.after_text(["fork"], attempts) == "Themes: fork. Your last 10 puzzles: fork 0 missed, 10 solved."
