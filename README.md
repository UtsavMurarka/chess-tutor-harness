# Chess Tutor

A local, single-user chess puzzle trainer with an AI tutor. It picks Lichess puzzles that fit your rating and weak spots, shows your result instantly, and then a tutor explains the puzzle in the chat. Every fact the tutor states comes from Stockfish through tool calls. The app remembers your attempts and the tutor's notes, and uses them to choose the next puzzle and to brief the tutor.

![Chess Tutor demo](assets/chessHarnessGIF.gif)

## Features

- **Personal onboarding.** Pick a level or type your rating, and name the areas you find hard.
- **Puzzles that adapt.** They're picked by your rating and by the themes you've missed recently, alternating with random themes for variety. Each puzzle comes with a reason for the pick that never gives the theme away.
- **Instant result.** Your move is played on the board straight away, even a wrong one. A card shows whether you solved it, the solution, your new rating, and your recent record on the puzzle's themes.
- **Tutor feedback on every puzzle,** solved or missed. The tutor checks positions with Stockfish, shows lines on the board, writes a plain-language explanation and saves one short note about how you play. You can ask follow-up questions.
- **Visible memory.** The Memory tab shows your profile, current weak themes, every attempt with the tutor's explanation, and the tutor's notes, which you can delete.
- **Visible tool calls.** Each tool call appears in the chat as a collapsible row with its input and output.

## How it works

### Architecture

```
Browser (React + Vite)                Python (FastAPI)
┌──────────────────────────┐   HTTP   ┌──────────────────────────────────────┐
│ Board │ Chat │ Memory    │ ───────▶ │ server.py   routes + current state   │
└──────────────────────────┘   /api   │   ├─ puzzles.py  pick / check / text ┼─▶ Lichess puzzle DB
                                      │   ├─ agent.py    tool loop ──────────┼─▶ LLM (OpenRouter)
                                      │   │    └─ tools.py ─▶ engine.py ─────┼─▶ Stockfish
                                      │   ├─ prompts.py  system prompt       │
                                      │   └─ memory.py   JSON files ─────────┼─▶ memory/*.json
                                      └──────────────────────────────────────┘
```

- **The browser has no chess rules.** It sends moves as UCI strings and draws whatever position the server returns.
- **The server checks every move** with `python-chess` and keeps the current puzzle and tutor conversation in a single in-memory state object, because the app is single-user.
- **The tutor is a hand-written tool loop** over an OpenAI-compatible chat API. It is not built on an agent framework.

### One puzzle, step by step

1. **`POST /api/puzzle/next`**
   - **Weak themes:** the teachable themes of your last 5 misses, or, before you have any misses, the areas you named during onboarding.
   - **Rating filter:** a puzzle within ±100 of your rating. The window widens if nothing matches.
   - **Theme filter:** every other puzzle is narrowed to a weak theme when one is available; the rest can be any theme.
   - **Reason text:** built by code from the rule that actually picked the puzzle, without naming the theme.
2. **You move: `POST /api/puzzle/move`.** The server checks the move against the Lichess solution; any checkmating move also counts.
   - *Continue:* the opponent's reply is played, and you move again.
   - *Solved or missed:* the attempt is saved, the rating moves ±20, and the response includes the position with your move on the board, the solution and your record. **This request never calls the model**, so the result is instant.
3. **The browser asks for feedback: `POST /api/puzzle/feedback`.** This starts a tutor session for the finished puzzle while the chat shows "Analysing…". If you click Next puzzle before the reply arrives, the reply is dropped from the chat, but its explanation and note are still saved.
4. **Follow-ups go through `POST /api/chat`.** You can keep asking until the session's request budget runs out.

### The tutor

```
  ┌─────────────────────┐                ┌────────────────────────┐
  │ Lichess puzzle DB   │                │ Memory                 │
  │ data/puzzles.csv    │                │ memory/*.json          │
  └──────────┬──────────┘                └────────────┬───────────┘
             │ position, solution,                    │ profile, last 10 notes,
             │ themes                                 │ last 10 attempts
             └───────────────────┬────────────────────┘
                                 ▼
            ┌─────────────────────────────────────────┐
            │ System prompt  ·  prompts.py            │
            │ rules + player + memory + task          │
            └────────────────────┬────────────────────┘
                                 ▼
            ┌─────────────────────────────────────────┐            ┌──────────────┐
chat ◀──────│ Agent loop  ·  agent.py                 │──requests─▶│ LLM          │
(text and   │ run_agent()                             │◀──replies──│ (OpenRouter) │
tool rows)  └───────────────────┬─┬───────────────────┘            └──────────────┘
                     tool calls │ ▲ results
                                ▼ │
            ┌─────────────────────┴───────────────────┐
            │ Tools  ·  tools.py                      │
            └───┬──────────────────┬────────────────┬─┘
                ▼                  ▼                ▼
      ┌──────────────────┐  ┌────────────┐  ┌──────────────┐
      │ Stockfish        │  │ Player's   │  │ Memory       │
      │ analyse_position │  │ board      │  │ notes.json   │
      │ evaluate_move    │  │ show_board │  │ save_note    │
      └──────────────────┘  └────────────┘  └──────────────┘
```

- **Facts reach the model by two paths.** Before the loop starts, the server writes the puzzle from the Lichess puzzle database and your memory into the system prompt. During the loop, the model asks for tools.
- **The tools reach three places:** Stockfish for analysis, the player's board for showing positions, and memory for saving notes. No tool reads the puzzle database.

**The loop** (`backend/agent.py`, `run_agent`):
1. Send the conversation and the tool definitions to the model.
2. Append the assistant message exactly as returned, including any reasoning details.
3. If the message has tool calls, run each one and append its result, then go back to step 1. A tool error is returned to the model as a result, never raised.
4. Otherwise, return the text plus a list of events (tool calls and text) for the UI.

**Request budget.** A puzzle session gets at most **4 model requests**, follow-ups included, and usually uses 2. On the last request the loop sends `tool_choice: "none"` plus a one-line instruction to answer now, so the session always ends with a text reply. Rate limits and API errors appear as notices in the chat and don't use up the budget.

**Tools** (`backend/tools.py`):

| Tool | Input | Returns |
|---|---|---|
| `analyse_position` | `fen` | Side to move, winning chance for each side, best move and line, material now and at the end of the line |
| `evaluate_move` | `fen`, `move` (SAN) | The mover's winning chance before and after, verdict (fine / inaccuracy / mistake / blunder), best move and line, the opponent's best reply line, material at the end of each line, and the FEN after the move |
| `show_board` | `fen`, optional `moves` | Moves the player's board to that position, checking every move is legal |
| `save_note` | `text` | Saves a one-line note about the player |

- **Verdicts.** Each verdict comes from the drop in winning chance (Stockfish's win/draw/loss estimate): ≥ 0.10 is an inaccuracy, ≥ 0.20 a mistake, ≥ 0.30 a blunder.
- **Validation.** FENs and moves are validated, and invalid input comes back as an error the model can correct.

**Context** (`backend/prompts.py`). The system prompt is built for each session from:
- the rules (state only what a tool result shows, and speak like a coach without mentioning tools or engine numbers);
- your profile;
- the last 10 tutor notes;
- your last 10 attempts;
- the current task, for a solved or a missed puzzle.

### Memory

Plain JSON files in `memory/` (git-ignored):

| File | Contents | Written by |
|---|---|---|
| `profile.json` | rating and onboarding answers | the app |
| `attempts.json` | one entry per finished puzzle: position, move played, solution, solved or not, themes, the tutor's explanation | the app |
| `notes.json` | the tutor's one-line observations | the tutor, through `save_note` |

Facts such as the rating, attempts and weak themes are written only by code. The tutor writes only notes.

## Getting started

### Requirements

- Python 3.12 or later
- Node.js 22 or later (tested with 24)
- Stockfish:
  - macOS: `brew install stockfish`
  - Linux (Debian/Ubuntu): `sudo apt install stockfish`
  - Windows: download from [stockfishchess.org](https://stockfishchess.org/download/) (or `winget install Stockfish.Stockfish`) and add it to `PATH` or set `STOCKFISH_PATH` in `.env`
- An [OpenRouter](https://openrouter.ai) API key. The default model is free.

### Install

```bash
# macOS / Linux
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cd frontend && npm install

# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
cd frontend; npm install
```

### Add your API key

Copy `.env.example` to `.env` in the project root (it is git-ignored) and set your key:

```
OPENROUTER_API_KEY=your-key-here
```

Write the key without quotes. A variable set in your shell overrides the file.

OpenRouter only offers some free models if your [privacy settings](https://openrouter.ai/settings/privacy) allow providers to log prompts. The prompts contain only chess data.

### Run

Use two terminals:

```bash
# 1. backend, from the project root
.venv/bin/uvicorn backend.server:app --port 8000        # macOS / Linux
.venv\Scripts\uvicorn backend.server:app --port 8000    # Windows

# 2. frontend
cd frontend && npm run dev
```

Open http://localhost:5173. The Vite dev server forwards `/api` calls to the backend on port 8000. Restart the backend after you change `.env` or any Python file.

## Usage

1. **Onboard.** On the first visit, choose your level or enter a rating, and answer the short questions.
2. **Click Next puzzle.** The card under the board says why this puzzle was picked, and which colour you play.
3. **Drag your move.** Pawns promote to a queen automatically. The card turns green or red straight away.
4. **Read the feedback.** The chat shows the tutor's tool calls (click a row to expand it), its note, and its explanation. The board follows the positions the tutor shows.
5. **Ask follow-ups** in the chat box while the session has requests left. Then click Next puzzle.
6. **Open the Memory tab** to see your profile, weak themes, attempts and notes. You can delete any note.

**To start over,** stop the backend and delete the files in `memory/`.

## Configuration

All settings are environment variables, which can also be set in `.env`:

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | none | API key for the model provider |
| `LLM_MODEL` | `nvidia/nemotron-3-ultra-550b-a55b:free` | Model id. It must support tool calling. |
| `LLM_BASE_URL` | `https://openrouter.ai/api/v1` | Any OpenAI-compatible endpoint |
| `STOCKFISH_PATH` | `stockfish` | Path to the Stockfish binary |

**Free-tier note:** OpenRouter's free models allow about 20 requests a minute and 50 a day. That's roughly 12–25 puzzles a day.

## HTTP API

| Method & path | Description |
|---|---|
| `GET /api/memory` | Profile, attempts, notes and current weak themes |
| `POST /api/onboarding` | Save level or rating, and the onboarding answers |
| `DELETE /api/notes/{id}` | Delete a tutor note |
| `POST /api/puzzle/next` | Pick a puzzle. Returns FEN, colour, rating and the reason. |
| `POST /api/puzzle/move` | Check a move (`{"uci": "e2e4"}`). Returns the next position, or the result. |
| `POST /api/puzzle/feedback` | Start the tutor on the puzzle that just finished. Returns chat events. |
| `POST /api/chat` | Send a follow-up message (`{"text": "..."}`). Returns chat events. |

## Project layout

```
backend/
  __init__.py   loads .env
  server.py     FastAPI routes, current puzzle and tutor session
  agent.py      the tool loop (run_agent)
  tools.py      tool schemas and the functions behind them
  prompts.py    builds the system prompt and task text
  engine.py     Stockfish wrapper
  puzzles.py    load, pick and check puzzles; reason and record text
  memory.py     JSON memory files
frontend/src/
  App.jsx       page layout and the puzzle flow
  api.js        fetch helpers
  bold.jsx      renders **bold** in tutor text
  components/   Board, Chat, MemoryPanel, Onboarding
data/puzzles.csv            the Lichess puzzle database (~28,000 puzzles)
tests/                      pytest suite
```

### Puzzle data

`data/puzzles.csv` is the [Lichess puzzle database](https://database.lichess.org/#puzzles) (CC0), with about 28,000 puzzles. Its columns are `PuzzleId, FEN, Moves, Rating, Themes`.

## Tests

```bash
.venv/bin/pytest -q        # macOS / Linux
.venv\Scripts\pytest -q    # Windows
```

The backend tests cover:
- puzzle checking and picking;
- the reason and record texts;
- the Stockfish wrapper;
- tool validation;
- the agent loop, against a fake client;
- the prompts;
- the server flow.

The model itself is never called. The frontend has no automated tests; `npm run build` checks that it compiles.
