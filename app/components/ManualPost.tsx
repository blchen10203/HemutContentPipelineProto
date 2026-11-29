"use client";
import { useState } from "react";

type Fields = { title: string; body: string; cta: string; url: string };

// Shows exactly what was typed. No API call, no checks, nothing saved.
export function ManualPost() {
  const [f, setF] = useState<Fields>({ title: "", body: "", cta: "", url: "" });
  const [shown, setShown] = useState<Fields | null>(null);
  const field = (k: keyof Fields, label: string, area = false) => (
    <label>{label}
      {area ? <textarea rows={6} value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
            : <input value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} />}
    </label>
  );
  return (
    <section>
      <p className="muted">Write the post yourself. It is shown below exactly as typed; nothing is posted.</p>
      {field("title", "Title")}
      {field("body", "Body", true)}
      {field("cta", "Button text (optional)")}
      {field("url", "Link (optional)")}
      <button className="primary" onClick={() => setShown(f)}>Create post</button>
      {shown && (
        <article className="card">
          <h4>{shown.title}</h4>
          <p className="body">{shown.body}</p>
          {shown.url ? <p><a href={shown.url} target="_blank" rel="noreferrer"><b>{shown.cta || shown.url} →</b></a></p>
                     : shown.cta && <p><b>{shown.cta}</b></p>}
        </article>
      )}
    </section>
  );
}
