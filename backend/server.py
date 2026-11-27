"""HTTP API for the browser, plus the single-user state: the current puzzle,
the finished puzzle waiting for feedback, and the tutor session."""
import contextlib

import chess
from fastapi import FastAPI, HTTPException

from backend import agent, engine, memory, prompts, puzzles

PUZZLE_BUDGET = 4               # LLM requests for a whole puzzle session
LEVEL_RATINGS = {"beginner": 800, "intermediate": 1400, "expert": 2000}
DEFAULT_RATING = 1400

STATE = {"puzzle": None, "session": None, "pending": None, "puzzles_seen": 0}


@contextlib.asynccontextmanager
async def lifespan(app):
    yield
    engine.close()  # stop Stockfish, or the server can't exit


app = FastAPI(lifespan=lifespan)


# ---- The tutor session: one conversation about the last missed puzzle ----

def start_session(task, kickoff, attempt_id=None):
    STATE["session"] = {
        "budget_left": PUZZLE_BUDGET, "attempt_id": attempt_id,
        "messages": [{"role": "system", "content": prompts.system_prompt(task)},
                     {"role": "user", "content": kickoff}],
    }
    return [{"type": "user", "text": kickoff}] + talk()


def talk():
    s = STATE["session"]
    events, used = agent.run_agent(agent.CLIENT, s["messages"], s["budget_left"])
    s["budget_left"] -= used
    if s["budget_left"] == 0:
        events.append(agent.notice("No requests left for this puzzle. Try the next one."))
    text = next((e["text"] for e in events if e["type"] == "text" and e["text"]), "")
    if s["attempt_id"] and text:  # the tutor's first real answer becomes the attempt's explanation
        memory.update("attempts", s["attempt_id"], {"explanation": text})
        s["attempt_id"] = None
    return events


def chat_open():
    s = STATE["session"]
    return s is not None and s["budget_left"] > 0


# ---- Rating ----

def rating():
    return memory.read("profile", {}).get("rating", DEFAULT_RATING)


def set_rating(value):
    profile = memory.read("profile", {})
    profile["rating"] = value
    memory.write("profile", profile)


# ---- Memory and onboarding ----

@app.get("/api/memory")
def get_memory():
    everything = memory.everything()
    profile = everything["profile"]
    if "rating" in profile:
        profile["level"] = prompts.level_for(profile["rating"])
    everything["weak_themes"] = puzzles.weak_themes(everything["attempts"], profile.get("answers", {}))[0]
    return everything


@app.post("/api/onboarding")
def onboarding(body: dict):
    start = int(body["rating"]) if body.get("rating") else LEVEL_RATINGS[body["level"]]
    memory.write("profile", {"rating": start, "answers": body.get("answers", {})})
    return {"profile": memory.read("profile", {})}


@app.delete("/api/notes/{id}")
def delete_note(id: str):
    memory.delete("notes", id)
    return {"ok": True}


# ---- Puzzles ----

@app.post("/api/puzzle/next")
def puzzle_next():
    STATE["session"] = None
    answers = memory.read("profile", {}).get("answers", {})
    weak, kind = puzzles.weak_themes(memory.read("attempts", []), answers)
    try:
        p, themed = puzzles.pick(rating(), weak, want_weak=STATE["puzzles_seen"] % 2 == 0)
    except RuntimeError as e:  # no puzzle file: tell the person how to fix it
        raise HTTPException(500, str(e))
    STATE["puzzles_seen"] += 1
    STATE["puzzle"] = puzzles.start(p)
    s = STATE["puzzle"]
    reason = puzzles.before_text(kind if themed else "variety", p["rating"], rating(), s["color"])
    return {"id": p["id"], "fen": s["board"].fen(), "color": s["color"], "rating": p["rating"], "reason": reason}


@app.post("/api/puzzle/move")
def puzzle_move(body: dict):
    """Answers at once and never calls the model. The tutor runs afterwards, in /api/puzzle/feedback."""
    s = STATE["puzzle"]
    if s is None:
        raise HTTPException(400, "No puzzle in progress")
    board, p = s["board"], s["puzzle"]
    try:
        result = puzzles.check(s, body["uci"])
    except ValueError as e:
        raise HTTPException(400, str(e))
    if result == "continue":
        return {"status": "continue", "fen": board.fen()}

    STATE["puzzle"] = None  # the puzzle is over either way
    solved = result == "solved"
    if solved:
        start = puzzles.start(p)  # a solve is recorded from the puzzle's first position
        fen, played, solution = start["board"].fen(), None, puzzles.solution_san(start)
        task = prompts.solved_task(fen, s["color"], solution, p["themes"])
        kickoff = "I solved it. Why does the solution work?"
    else:
        move = chess.Move.from_uci(body["uci"])
        fen, played, solution = board.fen(), board.san(move), puzzles.solution_san(s)
        board.push(move)  # the puzzle is over, so the wrong move can go on the board for the player to see
        task = prompts.missed_task(fen, s["color"], played, solution, p["themes"])
        kickoff = f"I played {played}. Why was that wrong?"

    set_rating(rating() + (puzzles.RATING_STEP if solved else -puzzles.RATING_STEP))
    attempt = memory.append("attempts", {"puzzle_id": p["id"], "fen": fen, "played": played,
                                         "solution": solution, "solved": solved, "themes": p["themes"]})
    STATE["pending"] = {"attempt_id": attempt["id"], "task": task, "kickoff": kickoff}
    return {"status": "solved" if solved else "missed", "fen": board.fen(), "solution": solution,
            "themes": p["themes"], "rating": rating(),
            "after": puzzles.after_text(p["themes"], memory.read("attempts", []))}


@app.post("/api/puzzle/feedback")
def puzzle_feedback():
    """Starts the tutor on the puzzle that just finished. This is the slow part: it calls the model."""
    pending = STATE["pending"]
    if pending is None:
        raise HTTPException(400, "No finished puzzle waiting for feedback")
    STATE["pending"] = None
    events = start_session(pending["task"], pending["kickoff"], attempt_id=pending["attempt_id"])
    return {"events": events, "chat_open": chat_open()}


# ---- Chat ----

@app.post("/api/chat")
def chat(body: dict):
    if not chat_open():
        raise HTTPException(400, "The chat is closed")
    STATE["session"]["messages"].append({"role": "user", "content": body["text"]})
    return {"events": talk(), "chat_open": chat_open()}
