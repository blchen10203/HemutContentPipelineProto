"use client";
import { useEffect, useState } from "react";

export default function Home() {
  const [claims, setClaims] = useState<number | null>(null);
  useEffect(() => {
    fetch("/api/health").then((r) => r.json()).then((d) => setClaims(d.claims));
  }, []);
  return <main>Hemut content pipeline: {claims ?? "…"} claims loaded</main>;
}
