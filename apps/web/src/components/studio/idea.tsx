"use client";

import { useState } from "react";

/** One prompt in, a whole production out. */
export function Idea({ onStart }: { onStart: (prompt: string, minutes: number) => Promise<boolean> }) {
  const [prompt, setPrompt] = useState("");
  const [minutes, setMinutes] = useState(3);
  const [busy, setBusy] = useState(false);

  return (
    <form className="idea" onSubmit={async (event) => {
      event.preventDefault();
      setBusy(true);
      if (!(await onStart(prompt.trim(), minutes))) setBusy(false);
    }}>
      <label htmlFor="idea">Describe your film</label>
      <textarea
        id="idea" rows={3} required minLength={10} maxLength={4000} value={prompt}
        onChange={(event) => setPrompt(event.target.value)}
        placeholder="A ten-year-old drummer with a mole on her left cheek crosses the savannah to bring back the rain…"
      />
      <div className="row">
        <label className="length">
          Minutes
          <input type="number" min={1} max={120} required value={minutes} onChange={(e) => setMinutes(Number(e.target.value))} />
        </label>
        <button className="primary-button" disabled={busy}>{busy ? "Starting…" : "Write my production"}</button>
        <span className="hint">Writes characters, locations, scenes, shots and dialogue for you to edit.</span>
      </div>
    </form>
  );
}
