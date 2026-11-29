"use client";
import { useState } from "react";
import { api } from "../api";

const MAX_SHOT = 4 * 1024 * 1024; // the server refuses more (Vercel's request limit is ~4.5 MB)

// The form only collects fields; every check runs on the server (knowledge/add_feature.py).
export function AddFeatureForm({ audiences }: { audiences: { id: string; label: string }[] }) {
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget; // React clears currentTarget once the handler awaits
    const data = new FormData(form);
    const shot = data.get("screenshot") as File | null;
    if (shot && shot.size > MAX_SHOT) return setMsg({ ok: false, text: "screenshot: keep it under 4 MB" });
    if (shot && !shot.size) data.delete("screenshot");
    setBusy(true); setMsg(null);
    try {
      const r = await api<{ message: string }>("/api/feature", { method: "POST", body: data });
      setMsg({ ok: true, text: r.message });
      form.reset();
    } catch (err) {
      setMsg({ ok: false, text: (err as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <label>Feature name<input name="name" /></label>
      <label>What it does (one line)<input name="does" /></label>
      <label>hemut.com page URL<input name="url" /></label>
      {[1, 2, 3].map((i) => <label key={i}>Ad wording {i}<input name="wordings" /></label>)}
      <label>Verified by (Name (Role))<input name="verified_by" /></label>
      <label>What pain does it fix? (one sentence, no numbers)<input name="pain" /></label>
      <fieldset>
        <legend>Which readers?</legend>
        {audiences.map((a) => <label key={a.id} className="check"><input type="checkbox" name="audiences" value={a.id} /> {a.label}</label>)}
      </fieldset>
      <label>Screenshot (optional)<input type="file" name="screenshot" accept=".png,.jpg,.jpeg,.webp" /></label>
      <label>Caption (if screenshot)<input name="caption" /></label>
      <button className="primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Add feature"}</button>
      {msg && <p className={msg.ok ? "success" : "error"}>{msg.text}</p>}
    </form>
  );
}
