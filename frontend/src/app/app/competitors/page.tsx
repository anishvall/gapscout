"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { CITIES, INDUSTRIES } from "@/lib/catalog";
import { preferredDatasetId } from "@/lib/datasets";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { RealPublicBanner } from "@/components/RealPublicBanner";

export default function CompetitorsPage() {
  const [datasets, setDatasets] = useState<any[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [city, setCity] = useState("San Jose");
  const [industry, setIndustry] = useState("gyms_fitness");
  const [businesses, setBusinesses] = useState<any[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<any>(null);
  const [error, setError] = useState("");
  const [realCompetitors, setRealCompetitors] = useState<any[]>([]);
  const [realTotal, setRealTotal] = useState(0);

  useEffect(() => {
    api<any[]>("/api/datasets").then((rows) => {
      setDatasets(rows);
      const preferred = preferredDatasetId(rows);
      if (preferred) setDatasetId(preferred);
    }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!datasetId) return;
    api<any[]>(`/api/datasets/${datasetId}/businesses?city=${encodeURIComponent(city)}&industry=${industry}`)
      .then(setBusinesses)
      .catch((e) => setError(e.message));
  }, [datasetId, city, industry]);

  useEffect(() => {
    api<any>(`/api/geo/competitors?city=${encodeURIComponent(city)}&industry=${industry}&limit=12`)
      .then((res) => {
        setRealCompetitors(res.competitors || []);
        setRealTotal(res.total || 0);
      })
      .catch(() => undefined);
  }, [city, industry]);

  function toggle(id: string) {
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id].slice(0, 4)));
  }

  async function compare() {
    setError("");
    try {
      const res = await api("/api/analyses/compare", {
        method: "POST",
        body: JSON.stringify({ business_ids: selected, dataset_id: datasetId }),
      });
      setComparison(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Compare failed");
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Competitor weakness analyzer</h1>
      <SyntheticBanner show={datasets.find((d) => d.id === datasetId)?.is_synthetic} />
      <RealPublicBanner />
      <div className="card p-5">
        <h2 className="font-medium">Real public competitor locations</h2>
        <p className="mt-1 text-sm text-[var(--muted)]">{realTotal} Overture places in {city}. These locations have no review text attached and are not the synthetic comparison set below.</p>
        <ul className="mt-3 space-y-1 text-sm">
          {realCompetitors.map((b) => (
            <li key={b.overture_id}>{b.name} · {b.city} · {b.taxonomy_primary || b.basic_category} · {b.relationship || "unclassified"}</li>
          ))}
        </ul>
      </div>
      <div className="flex flex-wrap gap-3">
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.record_count})</option>)}
        </select>
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={city} onChange={(e) => setCity(e.target.value)}>{CITIES.map((c) => <option key={c}>{c}</option>)}</select>
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={industry} onChange={(e) => setIndustry(e.target.value)}>
          {INDUSTRIES.filter((i) => i.slug !== "any").map((i) => <option key={i.slug} value={i.slug}>{i.label}</option>)}
        </select>
      </div>
      <div className="card p-5">
        <p className="text-sm text-[var(--muted)]">Select 2–4 businesses.</p>
        <ul className="mt-3 space-y-2 text-sm">
          {businesses.map((b) => (
            <li key={b.id}>
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={selected.includes(b.id)} onChange={() => toggle(b.id)} />
                {b.name} · {b.city}
              </label>
            </li>
          ))}
        </ul>
        <button onClick={compare} disabled={selected.length < 2} className="mt-4 rounded-lg bg-indigo-600 px-4 py-2 text-white disabled:opacity-50">Compare</button>
      </div>
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      {comparison ? (
        <div className="grid gap-4 md:grid-cols-2">
          {comparison.businesses.map((b: any) => (
            <div key={b.id} className="card p-5">
              <h2 className="font-medium">{b.name}</h2>
              <p className="text-sm text-[var(--muted)]">{b.review_count} reviews · avg rating {b.avg_rating}</p>
              <ul className="mt-3 space-y-1 text-sm">
                {(b.weaknesses || []).map((w: [string, number]) => <li key={w[0]}>{w[0]} · {w[1]}</li>)}
              </ul>
              {b.is_synthetic ? <p className="mt-2 text-xs text-orange-500">Synthetic demonstration business</p> : null}
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
