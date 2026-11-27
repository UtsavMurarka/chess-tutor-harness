import { useState } from "react";
import { post } from "../api.js";

const LEVELS = ["beginner", "intermediate", "expert"];
const EXPERIENCE = ["Less than a year", "1–3 years", "More than 3 years"];
const WEAK_AREAS = ["fork", "pin", "skewer", "hangingPiece", "discoveredAttack", "backRankMate", "mateIn2", "rookEndgame"];

export default function Onboarding({ onDone }) {
  const [level, setLevel] = useState("intermediate");
  const [rating, setRating] = useState("");
  const [experience, setExperience] = useState(EXPERIENCE[0]);
  const [goal, setGoal] = useState("");
  const [weak, setWeak] = useState([]);
  const [error, setError] = useState("");

  const toggleWeak = (area) =>
    setWeak((old) => (old.includes(area) ? old.filter((a) => a !== area) : [...old, area]));

  async function submit(ev) {
    ev.preventDefault();
    try {
      const answers = { experience, goal, weak_areas: weak };
      await post("/api/onboarding", rating ? { rating: Number(rating), answers } : { level, answers });
      onDone();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <form className="onboarding" onSubmit={submit}>
      <h2>Welcome! Tell the tutor about yourself.</h2>

      <fieldset>
        <legend>Your level</legend>
        {LEVELS.map((l) => (
          <label key={l}>
            <input type="radio" checked={level === l && !rating} onChange={() => { setLevel(l); setRating(""); }} /> {l}
          </label>
        ))}
        <label>
          or your rating: <input type="number" min="100" max="3000" value={rating} onChange={(e) => setRating(e.target.value)} />
        </label>
      </fieldset>

      <fieldset>
        <legend>How long have you played?</legend>
        <select value={experience} onChange={(e) => setExperience(e.target.value)}>
          {EXPERIENCE.map((x) => <option key={x}>{x}</option>)}
        </select>
      </fieldset>

      <fieldset>
        <legend>What's your main goal?</legend>
        <input value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="e.g. stop hanging pieces" />
      </fieldset>

      <fieldset>
        <legend>Which areas feel weak?</legend>
        {WEAK_AREAS.map((area) => (
          <label key={area}>
            <input type="checkbox" checked={weak.includes(area)} onChange={() => toggleWeak(area)} /> {area}
          </label>
        ))}
      </fieldset>

      <button type="submit">Start</button>
      {error && <p className="status">{error}</p>}
    </form>
  );
}
