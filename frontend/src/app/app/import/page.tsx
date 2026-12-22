"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";
import { SyntheticBanner } from "@/components/SyntheticBanner";

type Dataset = {
  id: string;
  name: string;
  source_type: string;
  is_synthetic: boolean;
  record_count: number;
  duplicate_count: number;
  provenance_note: string;
  data_origin?: string;
};

export default function ImportPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    setDatasets(await api<Dataset[]>("/api/datasets"));
  }
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, []);

  async function loadDemo() {
    setError("");
    setMessage("Loading synthetic seed…");
    try {
      const ds = await api<Dataset>("/api/datasets/load-demo", { method: "POST" });
      setMessage(`Loaded ${ds.record_count} synthetic records (${ds.duplicate_count} duplicates removed).`);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
    }
  }

  async function onImport(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    const body = new FormData();
    body.append("file", file);
    try {
      const ds = await api<Dataset>("/api/datasets/import", { method: "POST", body });
      setMessage(`Imported ${ds.record_count} records from ${ds.source_type}.`);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Import authorized data</h1>
      <p className="text-sm text-[var(--muted)]">CSV or JSON review files stay inside your organization. The demo seed is synthetic.</p>
      <SyntheticBanner show={datasets.some((d) => d.is_synthetic)} />
      <div className="grid gap-4 md:grid-cols-2">
        <div className="card space-y-3 p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-medium">Synthetic Bay Area seed</h2>
            <StatusBadge status="Synthetic data" />
          </div>
          <p className="text-sm text-[var(--muted)]">1,200+ labeled demonstration reviews across 8 cities and 10 industries.</p>
          <button onClick={loadDemo} className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Load synthetic dataset</button>
        </div>
        <form onSubmit={onImport} className="card space-y-3 p-5">
          <div className="flex items-center justify-between">
            <h2 className="font-medium">Authorized CSV / JSON</h2>
            <StatusBadge status="Fully implemented and tested" />
          </div>
          <input type="file" accept=".csv,.json,application/json,text/csv" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          <button className="rounded-lg border border-[var(--border)] px-4 py-2">Import file</button>
        </form>
      </div>
      {message ? <p className="text-sm text-emerald-600">{message}</p> : null}
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      <div className="card p-5">
        <h2 className="font-medium">Your datasets</h2>
        <ul className="mt-3 space-y-3 text-sm">
          {datasets.map((d) => (
            <li key={d.id} className="border-b border-[var(--border)] pb-3">
              <div className="font-medium">{d.name}</div>
              <div className="text-[var(--muted)]">{d.record_count} records · {d.duplicate_count} duplicates removed · {d.source_type} · {d.data_origin || (d.is_synthetic ? "synthetic_demo" : "authorized_import")}</div>
              <div className="text-[var(--muted)]">{d.provenance_note}</div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
