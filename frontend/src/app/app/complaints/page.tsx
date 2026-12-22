"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { latestAnalysis } from "@/lib/latest";
import { SyntheticBanner } from "@/components/SyntheticBanner";

export default function ComplaintsPage() {
  const [analysis, setAnalysis] = useState<any>(null);
  useEffect(() => { latestAnalysis().then(setAnalysis).catch(() => undefined); }, []);
  const r = analysis?.results;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Complaints and customer requests</h1>
      {!analysis ? <p className="text-sm">Run an analysis first. <Link className="underline" href="/app/analyze">New analysis</Link></p> : null}
      <SyntheticBanner show={r?.is_synthetic} />
      {r ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="card p-5">
            <h2 className="font-medium">Categorized complaints</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {(r.complaints || []).map((c: any) => (
                <li key={c.category} className="flex justify-between"><span>{c.label}</span><span>{c.count}</span></li>
              ))}
            </ul>
          </div>
          <div className="card p-5">
            <h2 className="font-medium">Explicit requests</h2>
            <ul className="mt-3 space-y-2 text-sm">
              {(r.requests || []).map((c: any) => (
                <li key={c.kind}>
                  <div className="flex justify-between"><span>{c.kind.replaceAll("_", " ")}</span><span>{c.count}</span></div>
                  <p className="text-xs text-[var(--muted)]">{(c.examples || []).slice(0, 2).join(" · ")}</p>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
      {analysis ? <Link href={`/app/analyses/${analysis.id}`} className="text-sm underline">Open evidence for this analysis</Link> : null}
    </div>
  );
}
