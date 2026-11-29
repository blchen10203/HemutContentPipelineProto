"use client";
import { useState } from "react";
import { Knowledge } from "./components/Knowledge";
import { ManualPost } from "./components/ManualPost";
import { WeeklyPlan } from "./components/WeeklyPlan";

const TABS = ["Manual post (Mode A)", "Weekly plan (Mode B)", "Knowledge"] as const;

export default function Home() {
  const [tab, setTab] = useState<(typeof TABS)[number]>(TABS[0]);
  return (
    <main>
      <h1>Hemut content pipeline</h1>
      <p className="muted">Drafts for human review only. Nothing is posted.</p>
      <nav role="tablist">
        {TABS.map((t) => <button key={t} role="tab" aria-selected={t === tab} onClick={() => setTab(t)}>{t}</button>)}
      </nav>
      {/* hidden, not unmounted: switching tabs keeps typed posts and drafted ads, as the Streamlit app did */}
      <div hidden={tab !== TABS[0]}><ManualPost /></div>
      <div hidden={tab !== TABS[1]}><WeeklyPlan /></div>
      <div hidden={tab !== TABS[2]}><Knowledge /></div>
    </main>
  );
}
