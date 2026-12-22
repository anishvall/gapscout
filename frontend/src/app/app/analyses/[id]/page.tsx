"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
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

export default function AnalysisDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [error, setError] = useState("");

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
  const chart = (r.opportunities || []).map((o: any) => ({ name: o.industry_label, score: o.opportunity_score }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{data.name}</h1>
          <p className="text-sm text-[var(--muted)]">{data.record_count} records · confidence {r.confidence?.score} · sample {r.confidence?.sample_size}</p>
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
        <p className="mt-2 text-sm">Data confidence score: <strong>{r.confidence?.score}</strong> · sample size {r.sample_size} · businesses {r.business_count}</p>
        <ul className="mt-2 list-disc pl-5 text-sm text-[var(--muted)]">
          {(r.limitations || []).map((x: string) => <li key={x}>{x}</li>)}
        </ul>
      </div>
      <div className="card p-5">
        <h2 className="mb-3 font-medium">Opportunity scores</h2>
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
              <Bar dataKey="score" fill="#6366f1" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr className="text-[var(--muted)]"><th className="py-2">Industry</th><th>Score</th><th>Confidence</th><th>n</th><th>Competitors</th><th>Estimates</th></tr></thead>
            <tbody>
              {(r.opportunities || []).map((o: any) => (
                <tr key={o.industry} className="border-t border-[var(--border)]">
                  <td className="py-2">{o.industry_label}</td>
                  <td>{o.opportunity_score}</td>
                  <td>{o.confidence_score}</td>
                  <td>{o.sample_size}</td>
                  <td>{o.competitor_count}</td>
                  <td className="text-xs text-[var(--muted)]">{o.estimates?.estimate_label}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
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
