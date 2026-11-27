import { useEffect, useRef, useState } from "react";
import { del, get, post } from "./api.js";
import Board from "./components/Board.jsx";
import Chat from "./components/Chat.jsx";
import MemoryPanel from "./components/MemoryPanel.jsx";
import Onboarding from "./components/Onboarding.jsx";

const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export default function App() {
  const [memory, setMemory] = useState(null);
  const [fen, setFen] = useState(START);
  const [orientation, setOrientation] = useState("white");
  const [draggable, setDraggable] = useState(false);
  const [card, setCard] = useState({ tone: "", text: "Click Next puzzle to start." }); // reason, then result
  const [error, setError] = useState("");
  const [events, setEvents] = useState([]);
  const [chatOpen, setChatOpen] = useState(false);
  const [busy, setBusy] = useState(false); // a quick request (next puzzle, a move) is running
  const [analysing, setAnalysing] = useState(false); // the tutor is thinking
  const [tab, setTab] = useState("chat");
  const puzzleRef = useRef(0); // which puzzle is on screen, so a late tutor reply for an old one is dropped

  const refreshMemory = () => get("/api/memory").then(setMemory);
  useEffect(() => {
    refreshMemory();
  }, []);

  // Quick API calls: lock the board while they run, report errors, then refresh memory.
  async function call(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      refreshMemory();
    }
  }

  // Add tutor events to the chat. The board follows the latest successful show_board call.
  function addEvents(newEvents) {
    setEvents((old) => [...old, ...newEvents]);
    const shown = newEvents.filter((e) => e.type === "tool" && e.name === "show_board" && !e.result.error);
    if (shown.length) setFen(shown[shown.length - 1].result.fen);
  }

  // Ask the tutor. This is slow, so it runs on its own; if the player has moved on by then, drop the reply.
  async function askTutor(path, body) {
    const id = puzzleRef.current;
    setAnalysing(true);
    try {
      const r = await post(path, body);
      if (id !== puzzleRef.current) return;
      addEvents(r.events);
      setChatOpen(r.chat_open);
    } catch (err) {
      if (id === puzzleRef.current) setError(err.message);
    } finally {
      if (id === puzzleRef.current) setAnalysing(false);
      refreshMemory();
    }
  }

  const nextPuzzle = () =>
    call(async () => {
      const p = await post("/api/puzzle/next");
      puzzleRef.current += 1;
      setAnalysing(false);
      setEvents([]);
      setChatOpen(false);
      setFen(p.fen);
      setOrientation(p.color);
      setDraggable(true);
      setCard({ tone: "", text: p.reason });
    });

  const puzzleMove = (uci) =>
    call(async () => {
      const r = await post("/api/puzzle/move", { uci });
      setFen(r.fen);
      if (r.status === "continue") return;
      setDraggable(false);
      const result = r.status === "solved" ? "Solved!" : `Missed. Solution: ${r.solution.join(" ")}.`;
      setCard({ tone: r.status, text: `${result} Rating ${r.rating}.\n${r.after}` });
      askTutor("/api/puzzle/feedback"); // not awaited: the result shows now, the tutor's reply comes later
    });

  const send = (text) => {
    setEvents((old) => [...old, { type: "user", text }]);
    askTutor("/api/chat", { text });
  };

  const deleteNote = (id) => call(() => del(`/api/notes/${id}`));

  if (!memory) return <p className="loading">Loading…</p>;
  if (!memory.profile.rating) return <Onboarding onDone={refreshMemory} />;

  return (
    <div className="app">
      <header>
        <h1>Chess Tutor</h1>
        <span className="rating">Rating {memory.profile.rating} · {memory.profile.level}</span>
      </header>
      <main>
        <section className="left">
          <Board fen={fen} orientation={orientation} draggable={draggable && !busy} onMove={puzzleMove} />
          <div className={`card ${card.tone}`}>{card.text}</div>
          {error && <p className="error">{error}</p>}
          <button onClick={nextPuzzle} disabled={busy}>Next puzzle</button>
        </section>
        <section className="right">
          <div className="tabs">
            <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>Chat</button>
            <button className={tab === "memory" ? "active" : ""} onClick={() => setTab("memory")}>Memory</button>
          </div>
          {tab === "chat" && <Chat events={events} chatOpen={chatOpen} analysing={analysing} onSend={send} />}
          {tab === "memory" && <MemoryPanel memory={memory} onDeleteNote={deleteNote} />}
        </section>
      </main>
    </div>
  );
}
