import { useEffect, useRef, useState } from "react";
import { withBold } from "../bold.jsx";

function parseArgs(args) {
  try {
    return JSON.parse(args);
  } catch {
    return args;
  }
}

// One line per tool call, e.g. "evaluate_move · Qxf2+ → blunder".
function toolSummary(e) {
  const args = parseArgs(e.args) || {};
  const moves = Array.isArray(args.moves) ? args.moves.join(" ") : args.moves; // models may send a string
  const what = args.move || moves || args.text || "";
  const outcome = e.result.error ? "error" : e.result.verdict || "";
  return [e.name, what].filter(Boolean).join(" · ") + (outcome ? ` → ${outcome}` : "");
}

function Event({ e }) {
  if (e.type === "user") return <div className="bubble user">{e.text}</div>;
  if (e.type === "text") return <div className="bubble tutor">{withBold(e.text)}</div>;
  if (e.type === "notice") return <div className="notice">{e.text}</div>;
  if (e.name === "save_note" && !e.result.error) return <div className="note">📝 Note: {parseArgs(e.args).text}</div>;
  return (
    <details className="tool">
      <summary>🔧 {toolSummary(e)}</summary>
      <pre>{JSON.stringify({ args: parseArgs(e.args), result: e.result }, null, 2)}</pre>
    </details>
  );
}

export default function Chat({ events, chatOpen, analysing, onSend }) {
  const [text, setText] = useState("");
  const list = useRef(null);

  // Keep the newest message in view.
  useEffect(() => {
    list.current.scrollTop = list.current.scrollHeight;
  }, [events, analysing]);

  function submit(ev) {
    ev.preventDefault();
    if (!text.trim()) return;
    onSend(text);
    setText("");
  }

  const closed = !chatOpen || analysing;
  return (
    <div className="chat">
      <div className="messages" ref={list}>
        {events.map((e, i) => <Event key={i} e={e} />)}
        {analysing && <div className="notice">Analysing…</div>}
      </div>
      <form onSubmit={submit}>
        <input
          value={text}
          onChange={(ev) => setText(ev.target.value)}
          disabled={closed}
          placeholder={chatOpen ? "Ask the tutor…" : "The chat opens after each puzzle"}
        />
        <button disabled={closed}>Send</button>
      </form>
    </div>
  );
}
