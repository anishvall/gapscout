"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, download } from "@/lib/api";
import { DynamicMap } from "@/components/DynamicMap";
import { StatusBadge } from "@/components/StatusBadge";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { RealPublicBanner } from "@/components/RealPublicBanner";

type Evidence = {
  id: string;
  text: string;
  business_name?: string;
  city: string;
  source: string;
  is_synthetic: boolean;
  explicit_statements: { type: string; text: string }[];
  inferred_conclusions: { type: string; text: string; evidence_type: string }[];
  provenance: { dataset_name?: string; provenance_note?: string; license_note?: string };
};

function formatScore(value: unknown) {
  return value === null || value === undefined ? "unavailable" : String(value);
}

export default function AnalysisDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [error, setError] = useState("");
  const [engine, setEngine] = useState<"v2" | "v1" | "compare">("v2");

  useEffect(() => {
    api<any>(`/api/analyses/${params.id}`).then(setData).catch((e) => setError(e.message));
  }, [params.id]);

  async function openEvidence(findingId: string) {
    const res = await api<{ evidence: Evidence[] }>(`/api/analyses/${params.id}/evidence?finding_id=${findingId}`);
    setEvidence(res.evidence);
  }

  async function save() {
    await api(`/api/analyses/${params.id}/save`, { method: "POST", body: JSON.stringify({}) });
    setData({ ...data, saved: true });
  }

  if (error) return <p className="text-red-500">{error}</p>;
  if (!data) return <p>Loading analysis…</p>;
  const r = data.results || {};
  const displayed = (r.opportunities || [])
    .map((o: any) => {
      if (engine === "v1") {
        return {
          ...o,
          ...(o.scoring_v1 || {}),
          industry: o.industry,
          industry_label: o.industry_label,
          estimates: o.estimates,
          score_comparison: o.score_comparison,
          scoring_v1: o.scoring_v1,
          scoring_v2: o.scoring_v2,
          explanations: null,
          consumer_interest: o.scoring_v2?.consumer_interest,
          stated_willingness_to_pay: o.scoring_v2?.stated_willingness_to_pay,
          evidence_tiers: o.scoring_v2?.evidence_tiers,
          rate_estimates: o.scoring_v2?.rate_estimates,
          provider_density: o.scoring_v2?.provider_density,
          unavailable_metrics: o.scoring_v2?.unavailable_metrics,
        };
      }
      if (engine === "v2") {
        return {
          ...o,
          ...(o.scoring_v2 || {}),
          industry: o.industry,
          industry_label: o.industry_label,
          estimates: o.scoring_v2?.estimates || o.estimates,
          score_comparison: o.score_comparison,
          scoring_v1: o.scoring_v1,
          scoring_v2: o.scoring_v2,
        };
      }
      return o;
    })
    .sort((a: any, b: any) => {
      const score = (row: any) => {
        if (engine === "v1") return row.score_comparison?.opportunity_score?.v1 ?? row.opportunity_score ?? -1;
        if (engine === "compare") return row.score_comparison?.opportunity_score?.v2 ?? row.opportunity_score ?? -1;
        return row.opportunity_score ?? -1;
      };
      return score(b) - score(a);
    });
  const chart = displayed.map((o: any) => ({
    name: o.industry_label,
    score: engine === "compare" ? (o.score_comparison?.opportunity_score?.v2 ?? o.opportunity_score) : o.opportunity_score,
    v1: o.score_comparison?.opportunity_score?.v1,
    v2: o.score_comparison?.opportunity_score?.v2,
  }));
  const top = displayed[0];
  const viewLabel = engine === "compare" ? "v1 vs v2" : `Scoring ${engine}`;
  const confidenceShown = engine === "v1" ? (r.confidence_v1?.score ?? top?.confidence_score) : (r.confidence_v2?.score ?? r.confidence?.score);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{data.name}</h1>
          <p className="text-sm text-[var(--muted)]">{data.record_count} records · viewing {viewLabel} · stored engine {r.scoring_version || "v2"} · confidence {confidenceShown} · sample {r.confidence?.sample_size}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={save} className="rounded-lg border border-[var(--border)] px-3 py-2 text-sm">{data.saved ? "Saved" : "Save analysis"}</button>
          <button onClick={() => download(`/api/reports/${params.id}.pdf`, `gapscout-${params.id}.pdf`)} className="rounded-lg bg-indigo-600 px-3 py-2 text-sm text-white">Export PDF</button>
        </div>
      </div>
      <SyntheticBanner show={r.is_synthetic} />
      <RealPublicBanner show={Boolean(r.geographic_intelligence?.available)} />
      <div className="flex flex-wrap gap-2">
        {Object.entries(r.implementation_status || {}).map(([k, v]) => (
          <StatusBadge key={k} status={String(v)} />
        ))}
      </div>
      <div className="card p-5">
        <h2 className="font-medium">Confidence and limitations</h2>
        <p className="mt-2 text-sm">Data confidence score: <strong>{confidenceShown}</strong> · sample size {r.sample_size} · businesses {r.business_count} · viewing {viewLabel}</p>
        {r.confidence_v1 && r.confidence_v2 ? (
          <p className="mt-1 text-sm text-[var(--muted)]">Confidence v1 {r.confidence_v1.score} · confidence v2 {r.confidence_v2.score}</p>
        ) : null}
        <ul className="mt-2 list-disc pl-5 text-sm text-[var(--muted)]">
          {(r.limitations || []).map((x: string) => <li key={x}>{x}</li>)}
        </ul>
      </div>
      <div className="card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-medium">Opportunity scores</h2>
          <div className="flex flex-wrap gap-2 text-sm">
            {(["v2", "v1", "compare"] as const).map((value) => (
              <button
                key={value}
                onClick={() => setEngine(value)}
                className={`rounded-lg border px-3 py-1 ${engine === value ? "border-indigo-500 bg-indigo-600 text-white" : "border-[var(--border)]"}`}
              >
                {value === "compare" ? "v1 vs v2" : `Scoring ${value}`}
              </button>
            ))}
          </div>
        </div>
        <p className="mb-3 text-sm text-[var(--muted)]">
          Default engine is Scoring v2. Scoring v1 is preserved for side-by-side review. Estimated profitability is labeled ESTIMATE and is excluded from the v2 measured opportunity score.
        </p>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chart}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" hide />
              <YAxis domain={[0, 100]} />
              <Tooltip
                contentStyle={{ background: "#0f1420", border: "1px solid #334155", color: "#e5e7eb" }}
                cursor={{ fill: "rgba(99,102,241,0.12)" }}
              />
              {engine === "compare" ? <Legend /> : null}
              {engine === "compare" ? <Bar dataKey="v1" fill="#64748b" name="Scoring v1" isAnimationActive={false} /> : null}
              <Bar dataKey={engine === "compare" ? "v2" : "score"} fill="#6366f1" name={engine === "compare" ? "Scoring v2" : "Score"} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr className="text-[var(--muted)]"><th className="py-2 pr-3">Industry</th><th className="pr-3">Score</th><th className="pr-3">v1</th><th className="pr-3">v2</th><th className="pr-3">Confidence</th><th className="pr-3">n</th><th className="pr-3">Competitors</th><th>Estimates</th></tr></thead>
            <tbody>
              {displayed.map((o: any) => (
                <tr key={o.industry} className="border-t border-[var(--border)]">
                  <td className="py-2">{o.industry_label}</td>
                  <td>{formatScore(o.opportunity_score)}</td>
                  <td>{formatScore(o.score_comparison?.opportunity_score?.v1)}</td>
                  <td>{formatScore(o.score_comparison?.opportunity_score?.v2)}</td>
                  <td>{formatScore(o.confidence_score)}</td>
                  <td>{o.sample_size}</td>
                  <td>{o.competitor_count}</td>
                  <td className="text-xs text-[var(--muted)]">{o.estimates?.estimate_label}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {top ? (
        <div className="card p-5 space-y-3">
          <h2 className="font-medium">Score explanation · {top.industry_label} · {viewLabel}</h2>
          {engine === "v1" ? (
            <p className="text-sm text-[var(--muted)]">
              Scoring v1 is preserved for comparison and does not emit structured v2 formulas. Switch to Scoring v2 to inspect rates, unavailable metrics, and supporting review IDs.
            </p>
          ) : (
            <p className="text-sm text-[var(--muted)]">
              Observed interest rate {formatScore(top.consumer_interest?.observed_rate ?? top.consumer_interest?.rate ?? top.scoring_v2?.consumer_interest?.observed_rate)} ·
              estimated interest rate {formatScore(top.consumer_interest?.estimated_rate ?? top.scoring_v2?.consumer_interest?.estimated_rate)} ·
              stated WTP rate {formatScore(top.stated_willingness_to_pay?.observed_rate ?? top.scoring_v2?.stated_willingness_to_pay?.observed_rate)} ·
              providers per 10k {formatScore(top.provider_density?.providers_per_10k ?? top.scoring_v2?.provider_density?.providers_per_10k)}
              {(top.provider_density?.population_status ?? top.scoring_v2?.provider_density?.population_status) === "unavailable"
                ? " (population not supplied)"
                : ""}
            </p>
          )}
          {engine !== "v1" && (top.unavailable_metrics || top.scoring_v2?.unavailable_metrics || []).length ? (
            <p className="text-sm">Unavailable metrics: {(top.unavailable_metrics || top.scoring_v2?.unavailable_metrics || []).join(", ")}</p>
          ) : null}
          {engine !== "v1" ? (
            <div className="space-y-2">
              <p className="text-sm text-[var(--muted)]">
                {(top.provider_density || top.scoring_v2?.provider_density)?.scarcity_threshold_note
                  || "8 providers per 10,000 residents is an uncalibrated planning assumption pending industry-specific validation."}
              </p>
              <h3 className="text-sm font-medium">Demand and purchasing evidence tiers</h3>
              <ul className="grid gap-2 md:grid-cols-2 text-sm">
                {(top.evidence_tiers || top.scoring_v2?.evidence_tiers || []).map((tier: any) => (
                  <li key={tier.key} className="rounded-lg border border-[var(--border)] p-3">
                    <div className="font-medium">{tier.tier}. {tier.label}</div>
                    <div className="text-xs text-[var(--muted)]">
                      {tier.status === "unavailable"
                        ? "unavailable"
                        : `observed ${formatScore(tier.observed_rate)} · estimated ${formatScore(tier.estimated_rate)} · n=${tier.review_count}`}
                    </div>
                    <div className="text-xs">{tier.transaction_validated ? "Transaction-validated" : "Not a completed purchase"}</div>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          <div className="grid gap-3 md:grid-cols-2">
            {Object.entries(top.components || {}).map(([key, value]) => (
              <div key={key} className="rounded-lg border border-[var(--border)] p-3 text-sm">
                <div className="flex justify-between gap-3 font-medium">
                  <span>{key.replaceAll("_", " ")}</span>
                  <span>{formatScore(value)}{key === "estimated_profitability" ? " ESTIMATE" : ""}</span>
                </div>
                <p className="mt-2 text-xs text-[var(--muted)]">
                  {engine === "v1"
                    ? `${key.replaceAll("_", " ")} is ${formatScore(value)} under preserved Scoring v1.`
                    : ((top.explanations || top.scoring_v2?.explanations || {})[key]?.summary || "No structured explanation for this engine.")}
                </p>
              </div>
            ))}
          </div>
          {top.score_comparison ? (
            <p className="text-sm text-[var(--muted)]">
              Opportunity delta v2 − v1: {formatScore(top.score_comparison.opportunity_score?.delta_v2_minus_v1)}.
              Insufficient supply v1 {formatScore(top.score_comparison.components?.insufficient_supply?.v1)} vs v2 {formatScore(top.score_comparison.components?.insufficient_supply?.v2)}.
            </p>
          ) : null}
        </div>
      ) : null}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="card p-5">
          <h2 className="font-medium">Categorized complaints</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {(r.complaints || []).map((c: any) => (
              <li key={c.category} className="flex justify-between gap-3">
                <button className="text-left underline" onClick={() => openEvidence(`complaint-${c.category}`)}>{c.label}</button>
                <span>{c.count}</span>
              </li>
            ))}
          </ul>
        </div>
        <div className="card p-5">
          <h2 className="font-medium">Explicit customer requests</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {(r.requests || []).map((c: any) => (
              <li key={c.kind} className="flex justify-between gap-3">
                <button className="text-left underline" onClick={() => openEvidence(`request-${c.kind}`)}>{c.kind.replaceAll("_", " ")}</button>
                <span>{c.count}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
      {r.geographic_intelligence?.available ? (
        <div className="card p-5">
          <h2 className="font-medium">Geographic intelligence</h2>
          <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-300">Real public data · kept separate from review scores</p>
          <p className="mt-2 text-sm text-[var(--muted)]">{r.geographic_intelligence.disclaimer}</p>
          <p className="text-sm">Search radius {r.geographic_intelligence.geographic_scope?.radius_miles} mi. {r.geographic_intelligence.population_methodology?.uncertainty_note}</p>
          <div className="mt-3 grid gap-3 md:grid-cols-4 text-sm">
            <div>Population<br /><strong>{r.geographic_intelligence.market?.population?.toLocaleString?.() ?? r.geographic_intelligence.market?.population ?? "Unavailable"}</strong></div>
            <div>Median income<br /><strong>{r.geographic_intelligence.market?.median_household_income != null ? `$${Number(r.geographic_intelligence.market.median_household_income).toLocaleString()}` : "Unavailable"}</strong></div>
            <div>Density / sq mi<br /><strong>{r.geographic_intelligence.market?.population_density_per_sq_mi ?? "Unavailable"}</strong></div>
            <div>Businesses / 10k<br /><strong>{r.geographic_intelligence.market?.businesses_per_10k_residents ?? "Unavailable"}</strong></div>
            <div>Broad mapped providers<br /><strong>{r.geographic_intelligence.market?.broad_mapped_provider_count ?? "Unavailable"}</strong></div>
            <div>Direct competitors<br /><strong>{r.geographic_intelligence.market?.direct_competitor_count ?? "Unavailable"}</strong></div>
          </div>
          <p className="mt-2 text-xs text-[var(--muted)]">
            Scope {r.geographic_intelligence.geographic_scope?.scope_type}
            {r.geographic_intelligence.geographic_scope?.radius_miles ? ` · ${r.geographic_intelligence.geographic_scope.radius_miles} miles` : ""}
            {" · "}{r.geographic_intelligence.population_methodology?.methodology}
            {r.geographic_intelligence.population_methodology?.uncertainty_note ? ` · ${r.geographic_intelligence.population_methodology.uncertainty_note}` : ""}
          </p>
          <p className="mt-2 text-xs text-[var(--muted)]">{r.geographic_intelligence.scoring_note}</p>
        </div>
      ) : null}
      <div className="card p-5">
        <h2 className="mb-3 font-medium">Geographic view</h2>
        <p className="mb-3 text-xs text-[var(--muted)]">Map points below come from the selected review dataset, not from Overture competitor locations.</p>
        <DynamicMap points={r.geo_points || []} boundary={r.geographic_intelligence?.boundary || null} />
      </div>
      <div className="card p-5">
        <h2 className="font-medium">Major findings</h2>
        <ul className="mt-3 space-y-3 text-sm">
          {(r.findings || []).map((f: any) => (
            <li key={f.id} className="border-b border-[var(--border)] pb-3">
              <button className="font-medium underline" onClick={() => openEvidence(f.id)}>{f.title}</button>
              <p className="text-[var(--muted)]">{f.summary}</p>
              <p className="text-xs">confidence {f.confidence} · n={f.sample_size} · {f.evidence_type}</p>
            </li>
          ))}
        </ul>
      </div>
      {evidence.length ? (
        <div className="card p-5">
          <h2 className="font-medium">Supporting evidence</h2>
          <ul className="mt-3 space-y-4 text-sm">
            {evidence.map((e) => (
              <li key={e.id} className="rounded-lg border border-[var(--border)] p-3">
                <div className="font-medium">{e.business_name} · {e.city}</div>
                <p className="mt-1">{e.text}</p>
                <p className="mt-2 text-xs text-[var(--muted)]">Source: {e.source} · {e.provenance?.dataset_name}</p>
                <p className="text-xs">Explicit: {(e.explicit_statements || []).map((s) => s.text).join("; ") || "none"}</p>
                <p className="text-xs">Inferred: {(e.inferred_conclusions || []).map((s) => s.text).join("; ") || "none"}</p>
                {e.is_synthetic ? <p className="text-xs text-orange-500">Synthetic demonstration review</p> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
