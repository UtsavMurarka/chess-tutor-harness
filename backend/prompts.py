"""Builds the system prompt: rules + what memory knows about the player + the current task."""
from backend import memory

RECENT_ATTEMPTS = 10
RECENT_NOTES = 10

RULES = """You are a chess tutor for one player.

RULES
- Only state chess facts that a tool result in this conversation shows: whether a move
  is good or bad, any line of moves, material won or lost, checks and captures.
- Check with a tool before you claim anything about a position.
- The player can't see your tools. Speak like a coach and never say where a fact came from:
  no "Stockfish", "the engine" or "the tools", no winning-chance percentages, no material
  scores. Say what happens on the board instead ("you lose your queen for a rook").
- Copy FENs exactly from this prompt or from tool results. Never write a FEN yourself.
- General advice the tools can't show ("develop your pieces") is fine, but give it as
  advice, not as a fact about this position.
- You have very few requests. Ask for every tool call you need in a single turn.
- Keep replies to a few sentences."""

# Every puzzle gets one note, solved or missed. It comes first, so the last reply is the explanation.
NOTE_ASK = ("Also call save_note once with a one-line observation about how this player plays "
            "(a habit, or a pattern across their recent attempts, not just today's result). "
            "Call it together with your first tool calls, before you explain: your last reply must be the explanation.")


def level_for(rating):
    if rating < 1200:
        return "beginner"
    if rating < 1800:
        return "intermediate"
    return "expert"


def player(profile):
    if "rating" not in profile:
        return "PLAYER\nRating unknown."
    lines = [f"Rating {profile['rating']} ({level_for(profile['rating'])})."]
    for question, answer in profile.get("answers", {}).items():
        if isinstance(answer, list):
            answer = ", ".join(answer)
        lines.append(f"{question}: {answer}")
    return "PLAYER\n" + "\n".join(lines)


def tutor_notes(notes):
    lines = [f"- {n['date']}: {n['text']}" for n in notes]
    return "TUTOR NOTES\n" + ("\n".join(lines) or "(none yet)")


def attempt_line(a):
    line = f"- {a['date']} puzzle ({', '.join(a['themes'])}): "
    if a["solved"]:
        return line + "solved"
    return line + f"missed, played {a['played']}, solution {a['solution'][0]}"


def recent_attempts(attempts):
    lines = [attempt_line(a) for a in attempts]
    return "RECENT ATTEMPTS\n" + ("\n".join(lines) or "(none yet)")


def system_prompt(task):
    profile = memory.read("profile", {})
    notes = memory.read("notes", [])[-RECENT_NOTES:]
    attempts = memory.read("attempts", [])[-RECENT_ATTEMPTS:]
    return "\n\n".join([RULES, player(profile), tutor_notes(notes),
                        recent_attempts(attempts), "CURRENT TASK\n" + task])


def missed_task(fen, color, played, solution, themes):
    return (f"The player is {color} in this puzzle position: {fen}\n"
            f"They played {played}. The solution was {' '.join(solution)}. Themes: {', '.join(themes)}.\n"
            "In plain chess terms, explain why their move fails and why the solution works.\n" + NOTE_ASK)


def solved_task(fen, color, solution, themes):
    return (f"The player is {color} in this puzzle position: {fen}\n"
            f"They solved it. The solution was {' '.join(solution)}. Themes: {', '.join(themes)}.\n"
            "In plain chess terms, briefly explain why the solution works.\n" + NOTE_ASK)
