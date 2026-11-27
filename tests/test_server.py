import chess
import pytest
from fastapi import HTTPException

from backend import agent, memory, puzzles, server
from tests.fixtures import P0000D, PUZZLE, TWO_MATES


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    monkeypatch.setattr(server, "STATE", {"puzzle": None, "session": None, "pending": None, "puzzles_seen": 0})


class FakeAgent:
    """Stands in for agent.run_agent: records each budget and 'uses' 2 requests."""

    def __init__(self):
        self.budgets = []

    def __call__(self, client, messages, budget):
        self.budgets.append(budget)
        return [{"type": "text", "text": "Because..."}], 2


@pytest.fixture
def fake_agent(monkeypatch):
    fake = FakeAgent()
    monkeypatch.setattr(agent, "run_agent", fake)
    return fake


def test_puzzle_session_budget_and_explanation(fake_agent):
    a = memory.append("attempts", {"played": "Qxf2+", "solution": ["Rd8"], "solved": False, "themes": []})
    events = server.start_session("task", "kick", attempt_id=a["id"])
    assert events[0] == {"type": "user", "text": "kick"}
    assert server.STATE["session"]["budget_left"] == 2 and server.chat_open()
    assert memory.read("attempts", [])[0]["explanation"] == "Because..."
    server.talk()
    assert server.STATE["session"]["budget_left"] == 0 and not server.chat_open()


def test_chat_refused_when_budget_spent(fake_agent, monkeypatch):  # Review Focus 3 (MVP)
    monkeypatch.setattr(server, "PUZZLE_BUDGET", 2)
    server.start_session("task", "kick")
    with pytest.raises(HTTPException) as e:
        server.chat({"text": "more?"})
    assert e.value.status_code == 400 and len(fake_agent.budgets) == 1


def test_next_puzzle_gives_a_reason(monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    r = server.puzzle_next()
    assert r["reason"] == "Variety: any theme, so it's not always your weak spots. Rated 1433 (you: 1400). You play Black."


def test_reason_from_a_missed_theme(monkeypatch):
    memory.append("attempts", {"solved": False, "themes": ["mateIn1"]})
    monkeypatch.setattr(puzzles, "PUZZLES", [{**TWO_MATES, "rating": 1400}])
    assert server.puzzle_next()["reason"].startswith("Practice: a theme you've missed recently.")


def test_miss_is_instant_and_shows_the_wrong_move(fake_agent, monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    server.puzzle_next()
    r = server.puzzle_move({"uci": "b6f2"})
    after = chess.Board(PUZZLE)
    after.push_uci("b6f2")
    assert r["status"] == "missed" and r["fen"] == after.fen() and fake_agent.budgets == []
    assert r["solution"] == ["Rd8", "Qxd8+", "Bxd8"] and r["rating"] == 1380
    assert r["after"] == "Themes: advantage, endgame, short."
    a = memory.read("attempts", [])[0]
    assert (a["fen"], a["played"], a["solved"]) == (PUZZLE, "Qxf2+", False)


def test_solve_records_the_line_from_the_start(fake_agent, monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    server.puzzle_next()
    assert server.puzzle_move({"uci": "f8d8"})["status"] == "continue"
    r = server.puzzle_move({"uci": "f6d8"})
    assert r["status"] == "solved" and r["rating"] == 1420 and fake_agent.budgets == []
    a = memory.read("attempts", [])[0]
    assert (a["fen"], a["played"], a["solution"], a["solved"]) == (PUZZLE, None, ["Rd8", "Qxd8+", "Bxd8"], True)


def test_solve_with_another_mate_records_the_lichess_line(monkeypatch):  # Review Focus 3
    monkeypatch.setattr(puzzles, "PUZZLES", [TWO_MATES])
    server.puzzle_next()
    assert server.puzzle_move({"uci": "e1e8"})["status"] == "solved"
    a = memory.read("attempts", [])[0]
    assert a["played"] is None and a["solution"] == ["Rd8#"]


def test_feedback_runs_once_per_attempt(fake_agent, monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    server.puzzle_next()
    server.puzzle_move({"uci": "b6f2"})
    f = server.puzzle_feedback()
    assert f["events"][0] == {"type": "user", "text": "I played Qxf2+. Why was that wrong?"} and f["chat_open"]
    assert memory.read("attempts", [])[0]["explanation"] == "Because..."
    with pytest.raises(HTTPException) as e:
        server.puzzle_feedback()
    assert e.value.status_code == 400


def test_feedback_after_a_solve(fake_agent, monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [TWO_MATES])
    server.puzzle_next()
    server.puzzle_move({"uci": "d1d8"})
    assert server.puzzle_feedback()["events"][0]["text"] == "I solved it. Why does the solution work?"


def test_memory_shows_weak_themes_and_ignores_old_mistakes_file():  # Review Focus 2
    memory.write("mistakes", [{"themes": ["fork"]}])
    memory.write("profile", {"rating": 1400, "answers": {"weak_areas": ["pin"]}})
    m = server.get_memory()
    assert m["weak_themes"] == ["pin"] and "mistakes" not in m
    assert memory.read("mistakes", []) == [{"themes": ["fork"]}]


def test_illegal_puzzle_move_is_400(monkeypatch):
    monkeypatch.setattr(puzzles, "PUZZLES", [P0000D])
    server.puzzle_next()
    with pytest.raises(HTTPException) as e:
        server.puzzle_move({"uci": "a1a8"})
    assert e.value.status_code == 400


def test_onboarding_sets_rating_from_level():
    server.onboarding({"level": "beginner", "answers": {"weak_areas": ["fork"]}})
    assert server.get_memory()["profile"] == {"rating": 800, "answers": {"weak_areas": ["fork"]}, "level": "beginner"}


def test_missing_puzzle_file_is_a_readable_error(monkeypatch):  # final review: Important 1
    monkeypatch.setattr(puzzles, "PUZZLES", [])
    with pytest.raises(HTTPException) as e:
        server.puzzle_next()
    assert e.value.status_code == 500 and "data/puzzles.csv" in e.value.detail


def test_chat_says_when_puzzle_budget_runs_out(fake_agent, monkeypatch):  # final review: Important 3
    monkeypatch.setattr(server, "PUZZLE_BUDGET", 2)
    events = server.start_session("task", "kick")
    assert events[-1] == agent.notice("No requests left for this puzzle. Try the next one.")


def test_explanation_saved_after_failed_first_request(monkeypatch):  # Review Focus 4
    replies = [([agent.notice("Rate limited, try again shortly.")], 0),
               ([{"type": "text", "text": "Because..."}], 2)]
    monkeypatch.setattr(agent, "run_agent", lambda client, messages, budget: replies.pop(0))
    a = memory.append("attempts", {"played": "Qxf2+", "solution": ["Rd8"], "solved": False, "themes": []})
    server.start_session("task", "kick", attempt_id=a["id"])
    server.chat({"text": "try again"})
    assert memory.read("attempts", [])[0]["explanation"] == "Because..."
