"use client";
import { useState } from "react";
import { api, type PlanItemView, type ResultView, type Usage } from "../api";
import { Ad } from "./Ad";

type Plan = { items: PlanItemView[]; skipped: string[] };
const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in the viewer's zone

function usageLine(u: Usage) {
  const input = u.input_tokens + u.cache_read_input_tokens + u.cache_creation_input_tokens;
  const thinking = u.thinking_tokens === null ? "thinking not reported" : `${u.thinking_tokens.toLocaleString()} thinking`;
  const cost = u.usd_estimate === null ? "no price for this model" : `≈ $${u.usd_estimate.toFixed(2)}`;
  return `API use: ${u.calls} calls · ${input.toLocaleString()} input tokens (${u.cache_read_input_tokens.toLocaleString()} from cache)`
    + ` · ${u.output_tokens.toLocaleString()} output (${thinking}) · ${cost}`;
}

function Result({ r }: { r: ResultView }) {
  return (
    <div>
      <h3>{r.pain}</h3>
      {r.status === "blocked_sensitive" && <p className="error"><b>Blocked: sensitive topic.</b> A human decides whether to write about this.</p>}
      {r.ads.map((ad, i) => <Ad key={i} ad={ad} />)}
      {r.status !== "blocked_sensitive" && r.ads.length === 0 && <p className="info">No draft passed the review checks this time. Run it again.</p>}
      {r.usage && <p className="muted small">{usageLine(r.usage)}</p>}
    </div>
  );
}

export function WeeklyPlan() {
  const [week, setWeek] = useState(today());
  const [plan, setPlan] = useState<Plan | null>(null);
  const [results, setResults] = useState<ResultView[]>([]);
  const [ready, setReady] = useState<number | null>(null); // null when not drafting
  const [errors, setErrors] = useState<string[]>([]);

  function changeWeek(w: string) { // drafts belong to one week's plan
    setWeek(w); setPlan(null); setResults([]); setErrors([]);
  }

  async function loadPlan(): Promise<Plan | null> {
    setErrors([]);
    try {
      const p = await api<Plan>(`/api/plan?week=${week}`);
      setPlan(p);
      return p;
    } catch (e) {
      setErrors([(e as Error).message]);
      return null;
    }
  }

  async function draftAll() {
    const p = plan ?? (await loadPlan());
    if (!p) return;
    setResults([]); setErrors([]); setReady(0);
    await Promise.all(p.items.map(async (item) => {
      try {
        const r = await api<ResultView>("/api/draft", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ week, index: item.index }),
        });
        setResults((rs) => [...rs, r]); // shown as soon as it is ready, titled by the pain it was drafted for
        setReady((n) => (n ?? 0) + r.ads.length);
      } catch (e) {
        setErrors((es) => [...es, `${item.pain}: ${(e as Error).message}`]);
      }
    }));
    setReady(null);
  }

  return (
    <section>
      <label>Week of <input type="date" value={week} onChange={(e) => changeWeek(e.target.value)} /></label>
      <div className="row">
        <button onClick={loadPlan} disabled={ready !== null}>Plan</button>
        <button className="primary" onClick={draftAll} disabled={ready !== null}>Draft all</button>
      </div>
      {plan && (
        <ol className="plan">
          {plan.items.map((i) => (
            <li key={i.index}><b>{i.pain}</b><br />{i.origin} · {i.format} · Hemut answer: {i.hemut_feature}<br /><i>Why:</i> {i.reason}</li>
          ))}
        </ol>
      )}
      {plan && plan.skipped.length > 0 && (
        <div><b>Left out:</b><ul>{plan.skipped.map((s, i) => <li key={i}>{s}</li>)}</ul></div>
      )}
      {ready !== null && <p className="status">Drafting the week: {ready} ad{ready === 1 ? "" : "s"} ready…</p>}
      {errors.length > 0 && (
        <div className="error">
          <b>Status: error.</b> Drafting stopped before it finished. Anything done so far was saved for review.
          <details><summary>Details</summary><pre>{errors.join("\n")}</pre></details>
        </div>
      )}
      {results.map((r, i) => <Result key={i} r={r} />)}
    </section>
  );
}
