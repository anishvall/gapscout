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
                <p className="mt-2 text-sm text-[var(--muted)]">Scoring {o.scoring_version || r.scoring_version || "v2"} · Confidence {o.confidence_score} · n={o.sample_size} · {o.competitor_count} competitors</p>
                <p className="mt-1 text-sm">Unmet demand {o.submetrics.unmet_demand_index ?? "unavailable"} · frustration {o.submetrics.customer_frustration_index ?? "unavailable"} · saturation {o.submetrics.market_saturation ?? "unavailable"}</p>
                <p className="mt-1 text-sm">Observed interest {o.consumer_interest?.observed_rate ?? o.consumer_interest?.rate ?? "unavailable"} · estimated interest {o.consumer_interest?.estimated_rate ?? "unavailable"} · stated WTP {o.stated_willingness_to_pay?.observed_rate ?? o.stated_willingness_to_pay?.rate ?? "unavailable"} · v1 score {o.score_comparison?.opportunity_score?.v1 ?? "—"} · v2 score {o.score_comparison?.opportunity_score?.v2 ?? "—"}</p>
                <p className="mt-2 text-xs text-[var(--muted)]">{o.estimates.estimate_label}: startup ${o.estimates.startup_cost_low}–${o.estimates.startup_cost_high}. Profitability {o.estimates.profitability_label || "ESTIMATE"} is excluded from the v2 measured score.</p>
                <Link href={`/app/analyses/${analysis.id}`} className="mt-2 inline-block text-sm underline">Inspect evidence</Link>
              </div>
            ))}
          </div>
        </>
      ) : null}
    </div>
  );
}
