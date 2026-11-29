"use client";
import { useEffect, useState } from "react";
import { api } from "../api";
import { AddFeatureForm } from "./AddFeatureForm";

type Row = Record<string, string | number>;
type Tables = { seasons: Row[]; features: Row[]; claims: Row[]; audiences: { id: string; label: string }[] };

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length) return <p className="muted">None.</p>;
  const cols = Object.keys(rows[0]);
  return (
    <div className="table">
      <table>
        <thead><tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{cols.map((c) => <td key={c}>{r[c]}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export function Knowledge() {
  const [t, setT] = useState<Tables | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Tables>("/api/knowledge").then(setT).catch((e) => setError(e.message)); }, []);
  if (error) return <p className="error">{error}</p>;
  if (!t) return <p className="muted">Loading…</p>;
  return (
    <section>
      <h3>Seasons</h3><Table rows={t.seasons} />
      <h3>Features</h3><Table rows={t.features} />
      <h3>Claims</h3><Table rows={t.claims} />
      <h3>Add feature</h3><AddFeatureForm audiences={t.audiences} />
    </section>
  );
}
