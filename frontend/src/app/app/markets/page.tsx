"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { DynamicMap } from "@/components/DynamicMap";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { CITIES, INDUSTRIES } from "@/lib/catalog";
import { preferredDatasetId } from "@/lib/datasets";

export default function MarketsPage() {
  const [datasets, setDatasets] = useState<any[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [city, setCity] = useState("San Jose");
  const [industry, setIndustry] = useState("any");
  const [points, setPoints] = useState<any[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api<any[]>("/api/datasets").then((rows) => {
      setDatasets(rows);
      const preferred = preferredDatasetId(rows);
      if (preferred) setDatasetId(preferred);
    }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!datasetId) return;
    const params = new URLSearchParams();
    if (city) params.set("city", city);
    if (industry) params.set("industry", industry);
    api<any[]>(`/api/datasets/${datasetId}/businesses?${params.toString()}`)
      .then((rows) => setPoints(rows.filter((r) => r.lat && r.lng)))
      .catch((e) => setError(e.message));
  }, [datasetId, city, industry]);

  const synthetic = datasets.find((d) => d.id === datasetId)?.is_synthetic;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Geographic market explorer</h1>
      <SyntheticBanner show={synthetic} />
      <div className="flex flex-wrap gap-3">
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
          {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={city} onChange={(e) => setCity(e.target.value)}>
          {CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={industry} onChange={(e) => setIndustry(e.target.value)}>
          {INDUSTRIES.map((i) => <option key={i.slug} value={i.slug}>{i.label}</option>)}
        </select>
      </div>
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      <p className="text-sm text-[var(--muted)]">{points.length} businesses in view. Map tiles © OpenStreetMap. No paid Mapbox token required.</p>
      <DynamicMap points={points} />
    </div>
  );
}
