from backend import memory, prompts


def test_level_for():
    assert [prompts.level_for(r) for r in (1100, 1500, 1900)] == ["beginner", "intermediate", "expert"]


def test_system_prompt_has_every_section():
    memory.write("profile", {"rating": 1420, "answers": {"goal": "stop blundering"}})
    memory.append("notes", {"text": "misses checks"})
    memory.append("attempts", {"played": "Nc3", "solution": ["Qd5"], "solved": False, "themes": ["fork"]})
    p = prompts.system_prompt("TASK-TEXT")
    for part in ("RULES", "1420", "intermediate", "stop blundering", "misses checks",
                 "RECENT ATTEMPTS", "Nc3", "Qd5", "CURRENT TASK", "TASK-TEXT"):
        assert part in p


def test_attempt_lines():
    solved = {"date": "2026-11-26", "themes": ["fork"], "solved": True, "played": None, "solution": ["Nf3"]}
    missed = {"date": "2026-11-26", "themes": ["pin"], "solved": False, "played": "Qh6", "solution": ["Ne5", "gxf4"]}
    assert prompts.attempt_line(solved) == "- 2026-11-26 puzzle (fork): solved"
    assert prompts.attempt_line(missed) == "- 2026-11-26 puzzle (pin): missed, played Qh6, solution Ne5"


def test_only_recent_attempts_and_notes_included():
    for i in range(12):
        memory.append("attempts", {"played": f"m{i}x", "solution": ["b"], "solved": False, "themes": []})
        memory.append("notes", {"text": f"note-{i}-end"})
    p = prompts.system_prompt("t")
    assert "m11x" in p and "m1x" not in p
    assert "note-11-end" in p and "note-1-end" not in p


def test_tasks_contain_their_facts_and_ask_for_a_note():
    t = prompts.missed_task("FEN1", "black", "Qxf2+", ["Rd8", "Qxd8+", "Bxd8"], ["short"])
    assert all(s in t for s in ("FEN1", "black", "Qxf2+", "Rd8 Qxd8+ Bxd8", "save_note"))
    s = prompts.solved_task("FEN2", "white", ["Rd8", "Qxd8+"], ["fork"])
    assert all(x in s for x in ("FEN2", "white", "Rd8 Qxd8+", "fork", "save_note"))
    assert "save_note" not in prompts.RULES
