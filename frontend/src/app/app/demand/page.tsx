"use client";

import { FormEvent, useState } from "react";
import { api } from "@/lib/api";
import { SyntheticBanner } from "@/components/SyntheticBanner";

const EXAMPLES = [
  "What are residents of Campbell repeatedly requesting that local businesses do not provide?",
  "What services are homeowners in Los Gatos struggling to find?",
  "What are the most common complaints about gyms in San Jose?",
  "What products are people traveling outside their neighborhood to purchase?",
];

export default function DemandPage() {
  const [query, setQuery] = useState(EXAMPLES[2]);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      setResult(await api("/api/demand/query", { method: "POST", body: JSON.stringify({ query }) }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed");
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Consumer demand search</h1>
      <p className="text-sm text-[var(--muted)]">Deterministic natural-language queries over the structured dataset. Answers cite reviews and do not invent demand.</p>
      <form onSubmit={onSubmit} className="card space-y-3 p-5">
        <textarea className="min-h-24 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={query} onChange={(e) => setQuery(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button type="button" key={ex} onClick={() => setQuery(ex)} className="rounded-full border border-[var(--border)] px-3 py-1 text-xs">{ex}</button>
          ))}
        </div>
        <button className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Search</button>
      </form>
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      {result ? (
        <div className="space-y-4">
          <SyntheticBanner show={result.is_synthetic} />
          <div className="card p-5">
            <p>{result.answer}</p>
            <p className="mt-2 text-sm text-[var(--muted)]">Matches {result.match_count} / {result.sample_size}</p>
            <ul className="mt-2 list-disc pl-5 text-sm text-[var(--muted)]">
              {(result.limitations || []).map((x: string) => <li key={x}>{x}</li>)}
            </ul>
          </div>
          <div className="card p-5">
            <h2 className="font-medium">Cited evidence</h2>
            <ul className="mt-3 space-y-3 text-sm">
              {(result.evidence || []).slice(0, 8).map((e: any) => (
                <li key={e.id} className="border-b border-[var(--border)] pb-2">
                  <div className="font-medium">{e.business_name} · {e.city}</div>
                  <p>{e.text}</p>
                  {e.is_synthetic ? <p className="text-xs text-orange-500">Synthetic demonstration review</p> : null}
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </div>
  );
}
