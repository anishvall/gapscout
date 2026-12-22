"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { RealPublicBanner } from "@/components/RealPublicBanner";

type Dataset = { id: string; name: string; record_count: number; is_synthetic: boolean };
type Analysis = { id: string; name: string; record_count: number; saved: boolean; is_synthetic: boolean };

export default function DashboardPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [analyses, setAnalyses] = useState<Analysis[]>([]);
  const [health, setHealth] = useState<{ feature_status?: Record<string, string> }>({});
  const [geo, setGeo] = useState<{ available?: boolean; retrieved_at?: string; record_counts?: Record<string, number> }>({});
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api<Dataset[]>("/api/datasets"),
      api<Analysis[]>("/api/analyses"),
      api<{ feature_status: Record<string, string> }>("/api/health"),
      api<{ available?: boolean; retrieved_at?: string; record_counts?: Record<string, number> }>("/api/geo/status"),
    ])
      .then(([d, a, h, g]) => {
        setDatasets(d);
        setAnalyses(a);
        setHealth(h);
        setGeo(g);
      })
      .catch((e) => setError(e.message));
  }, []);

  const synthetic = datasets.some((d) => d.is_synthetic);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <p className="text-sm text-[var(--muted)]">Select a market, import data, and inspect evidence-backed findings.</p>
      </div>
      <SyntheticBanner show={synthetic} />
      <RealPublicBanner show={Boolean(geo.available)} />
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="card p-5"><div className="text-sm text-[var(--muted)]">Datasets</div><div className="text-3xl font-semibold">{datasets.length}</div></div>
        <div className="card p-5"><div className="text-sm text-[var(--muted)]">Analyses</div><div className="text-3xl font-semibold">{analyses.length}</div></div>
        <div className="card p-5"><div className="text-sm text-[var(--muted)]">Review records</div><div className="text-3xl font-semibold">{datasets.reduce((s, d) => s + d.record_count, 0)}</div></div>
      </div>
      {geo.available ? (
        <div className="card p-5 text-sm">
          <div className="font-medium">Live geographic snapshot</div>
          <p className="mt-1 text-[var(--muted)]">
            Retrieved {geo.retrieved_at ? new Date(geo.retrieved_at).toLocaleString() : "unknown"} · {geo.record_counts?.markets ?? 0} markets · {(geo.record_counts?.competitors ?? 0).toLocaleString()} real Overture competitors.
            Review datasets remain labeled separately.
          </p>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-3">
        <Link href="/app/import" className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Import or load demo data</Link>
        <Link href="/app/analyze" className="rounded-lg border border-[var(--border)] px-4 py-2">Run analysis</Link>
      </div>
      <div className="card p-5">
        <h2 className="font-medium">Recent analyses</h2>
        <ul className="mt-3 space-y-2 text-sm">
          {analyses.slice(0, 6).map((a) => (
            <li key={a.id} className="flex items-center justify-between">
              <Link href={`/app/analyses/${a.id}`} className="underline">{a.name}</Link>
              <span className="text-[var(--muted)]">{a.record_count} records</span>
            </li>
          ))}
          {analyses.length === 0 ? <li className="text-[var(--muted)]">No analyses yet.</li> : null}
        </ul>
      </div>
      <div className="card p-5">
        <h2 className="font-medium">Feature status</h2>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          {Object.entries(health.feature_status || {}).map(([k, v]) => (
            <div key={k} className="flex items-center justify-between gap-3 text-sm">
              <span>{k.replaceAll("_", " ")}</span>
              <StatusBadge status={v} />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
