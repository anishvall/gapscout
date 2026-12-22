"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { latestAnalysis } from "@/lib/latest";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { StatusBadge } from "@/components/StatusBadge";

export default function OpportunitiesPage() {
  const [analysis, setAnalysis] = useState<any>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    latestAnalysis().then(setAnalysis).catch((e) => setError(e.message));
  }, []);
  const r = analysis?.results;
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Opportunity discovery</h1>
      <StatusBadge status="Fully implemented and tested" />
      {error ? <p className="text-red-500">{error}</p> : null}
      {!analysis ? <p className="text-sm text-[var(--muted)]">Run an analysis first. <Link className="underline" href="/app/analyze">New analysis</Link></p> : null}
      <SyntheticBanner show={r?.is_synthetic} />
      {r ? (
        <>
          <p className="text-sm text-[var(--muted)]">From {analysis.name}. Filters: budget {analysis.budget ?? "—"}, min earnings {analysis.min_earnings ?? "—"}.</p>
          <div className="space-y-3">
            {(r.opportunities || []).map((o: any, idx: number) => (
              <div key={o.industry} className="card p-5">
                <div className="flex items-center justify-between">
                  <h2 className="font-medium">{idx + 1}. {o.industry_label}</h2>
                  <div className="text-2xl font-semibold">{o.opportunity_score}</div>
                </div>
                <p className="mt-2 text-sm text-[var(--muted)]">Confidence {o.confidence_score} · n={o.sample_size} · {o.competitor_count} competitors</p>
                <p className="mt-1 text-sm">Unmet demand {o.submetrics.unmet_demand_index} · frustration {o.submetrics.customer_frustration_index} · saturation {o.submetrics.market_saturation}</p>
                <p className="mt-2 text-xs text-[var(--muted)]">{o.estimates.estimate_label}: startup ${o.estimates.startup_cost_low}–${o.estimates.startup_cost_high}</p>
                <Link href={`/app/analyses/${analysis.id}`} className="mt-2 inline-block text-sm underline">Inspect evidence</Link>
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  );
}
