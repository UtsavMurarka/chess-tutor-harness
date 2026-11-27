import { withBold } from "../bold.jsx";

// Everything the app remembers about the player, straight from memory/*.json.
export default function MemoryPanel({ memory, onDeleteNote }) {
  const { profile, attempts, notes, weak_themes } = memory;
  return (
    <div className="memory">
      <h3>Profile</h3>
      <p>Rating {profile.rating} ({profile.level})</p>
      <ul>
        {Object.entries(profile.answers || {}).map(([q, a]) => (
          <li key={q}>{q}: {Array.isArray(a) ? a.join(", ") || "—" : a || "—"}</li>
        ))}
      </ul>

      <h3>Weak themes</h3>
      <p>{weak_themes.join(", ") || "none yet"}</p>

      <h3>Attempts ({attempts.length})</h3>
      <ul>
        {[...attempts].reverse().map((a) => (
          <li key={a.id}>
            <b>{a.solved ? "✓" : "✗"} {a.date}:</b>{" "}
            {a.solved ? "solved" : `played ${a.played}, solution ${a.solution[0]}`} ({a.themes.join(", ")})
            {a.explanation && <p className="explanation">{withBold(a.explanation)}</p>}
          </li>
        ))}
      </ul>

      <h3>Tutor notes ({notes.length})</h3>
      <ul>
        {notes.map((n) => (
          <li key={n.id}>
            {n.date}: {n.text} <button onClick={() => onDeleteNote(n.id)}>delete</button>
          </li>
        ))}
      </ul>
    </div>
  );
}
