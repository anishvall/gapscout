"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { CITIES, INDUSTRIES } from "@/lib/catalog";
import { preferredDatasetId } from "@/lib/datasets";

type Dataset = { id: string; name: string; record_count: number };

export default function AnalyzePage() {
  const router = useRouter();
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    dataset_id: "",
    city: "San Jose",
    zip_code: "",
    radius_miles: 15,
    industry: "any",
    budget: 100000,
    min_earnings: 150000,
    max_employees: 10,
    save: true,
    scoring_version: "v2",
  });

  useEffect(() => {
    api<Dataset[]>("/api/datasets").then((rows) => {
      setDatasets(rows);
      const preferred = preferredDatasetId(rows);
      if (preferred) setForm((f) => ({ ...f, dataset_id: preferred }));
    }).catch((e) => setError(e.message));
  }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api<{ id: string }>("/api/analyses", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          zip_code: form.zip_code || null,
          budget: Number(form.budget) || null,
          min_earnings: Number(form.min_earnings) || null,
          max_employees: Number(form.max_employees) || null,
        }),
      });
      router.push(`/app/analyses/${res.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-semibold">New market analysis</h1>
      <form onSubmit={onSubmit} className="card space-y-4 p-6">
        <label className="block text-sm">Dataset
          <select className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.dataset_id} onChange={(e) => setForm({ ...form, dataset_id: e.target.value })}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.record_count})</option>)}
          </select>
        </label>
        <label className="block text-sm">City
          <select className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })}>
            {CITIES.map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label className="block text-sm">ZIP (optional)
          <input className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.zip_code} onChange={(e) => setForm({ ...form, zip_code: e.target.value })} placeholder="95008" />
        </label>
        <label className="block text-sm">Radius (miles)
          <input type="number" className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.radius_miles} onChange={(e) => setForm({ ...form, radius_miles: Number(e.target.value) })} />
        </label>
        <label className="block text-sm">Industry
          <select className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })}>
            {INDUSTRIES.map((i) => <option key={i.slug} value={i.slug}>{i.label}</option>)}
          </select>
        </label>
        <div className="grid gap-3 md:grid-cols-3">
          <label className="block text-sm">Budget
            <input type="number" className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.budget} onChange={(e) => setForm({ ...form, budget: Number(e.target.value) })} />
          </label>
          <label className="block text-sm">Min earnings
            <input type="number" className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.min_earnings} onChange={(e) => setForm({ ...form, min_earnings: Number(e.target.value) })} />
          </label>
          <label className="block text-sm">Max employees
            <input type="number" className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.max_employees} onChange={(e) => setForm({ ...form, max_employees: Number(e.target.value) })} />
          </label>
        </div>
        <label className="block text-sm">Scoring engine
          <select className="mt-1 w-full rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={form.scoring_version} onChange={(e) => setForm({ ...form, scoring_version: e.target.value })}>
            <option value="v2">Scoring v2 (default, rate-normalized)</option>
            <option value="v1">Scoring v1 (preserved comparison engine)</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.save} onChange={(e) => setForm({ ...form, save: e.target.checked })} />
          Save this analysis
        </label>
        {error ? <p className="text-sm text-red-500">{error}</p> : null}
        <button disabled={busy || !form.dataset_id} className="rounded-lg bg-indigo-600 px-4 py-2 text-white disabled:opacity-50">
          {busy ? "Analyzing…" : "Run analysis"}
        </button>
      </form>
    </div>
  );
}
