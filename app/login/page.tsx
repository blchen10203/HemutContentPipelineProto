"use client";
import { useState } from "react";

export default function Login() {
  const [phrase, setPhrase] = useState("");
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const r = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phrase }),
    });
    if (r.status === 204) location.href = "/";
    else setError(r.status === 401 ? "Wrong phrase." : `Could not log in (HTTP ${r.status}).`);
  }

  return (
    <main style={{ maxWidth: 360, margin: "15vh auto", fontFamily: "system-ui, sans-serif" }}>
      <h1>Hemut content pipeline</h1>
      <form onSubmit={submit}>
        <label>
          Phrase
          <input type="password" value={phrase} onChange={(e) => setPhrase(e.target.value)} autoFocus
                 style={{ display: "block", width: "100%", margin: "6px 0 12px", padding: 8 }} />
        </label>
        <button type="submit">Enter</button>
      </form>
      {error && <p role="alert" style={{ color: "#b00020" }}>{error}</p>}
    </main>
  );
}
