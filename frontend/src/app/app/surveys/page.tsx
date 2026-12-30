"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

function optionalCoordinate(raw: string, minimum: number, maximum: number, label: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const value = Number(trimmed);
  if (!Number.isFinite(value) || value < minimum || value > maximum) {
    throw new Error(`${label} must be a finite number between ${minimum} and ${maximum}`);
  }
  return value;
}

export default function SurveysPage() {
  const [surveys, setSurveys] = useState<any[]>([]);
  const [title, setTitle] = useState("San Jose local service feedback");
  const [industry, setIndustry] = useState("automotive_repair");
  const [city, setCity] = useState("San Jose");
  const [lat, setLat] = useState("");
  const [lng, setLng] = useState("");
  const [error, setError] = useState("");

  async function refresh() {
    setSurveys(await api("/api/consumer/surveys"));
  }
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
  }, []);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const payload: Record<string, unknown> = { title, industry, city: city.trim() || null };
      const parsedLat = optionalCoordinate(lat, -90, 90, "Latitude");
      const parsedLng = optionalCoordinate(lng, -180, 180, "Longitude");
      if (parsedLat !== null) payload.lat = parsedLat;
      if (parsedLng !== null) payload.lng = parsedLng;
      await api("/api/consumer/surveys", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">First-party surveys</h1>
        <StatusBadge status="Fully implemented and tested" />
      </div>
      <p className="text-sm text-[var(--muted)]">
        Create a survey and share the local form yourself. GapScout does not send email, SMS, or contact anyone.
      </p>
      <form onSubmit={onCreate} className="card space-y-3 p-5">
        <label className="block text-sm">Survey title
          <input className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2" value={title} onChange={(e) => setTitle(e.target.value)} />
        </label>
        <label className="block text-sm">Industry
          <input className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2" value={industry} onChange={(e) => setIndustry(e.target.value)} />
        </label>
        <label className="block text-sm">City
          <input className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2" value={city} onChange={(e) => setCity(e.target.value)} />
        </label>
        <div className="grid gap-3 md:grid-cols-2">
          <label className="block text-sm">Latitude (optional)
            <input className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2" inputMode="decimal" placeholder="Leave blank if unknown" value={lat} onChange={(e) => setLat(e.target.value)} />
          </label>
          <label className="block text-sm">Longitude (optional)
            <input className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-3 py-2" inputMode="decimal" placeholder="Leave blank if unknown" value={lng} onChange={(e) => setLng(e.target.value)} />
          </label>
        </div>
        <button className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Create survey</button>
      </form>
      {error && <p className="text-sm text-red-500">{error}</p>}
      <div className="space-y-3">
        {surveys.map((survey) => (
          <div key={survey.id} className="card space-y-1 p-4 text-sm">
            <div className="font-medium">{survey.title}</div>
            <div>Industry: {survey.industry} · City: {survey.city || "unspecified"}</div>
            <div>
              Coordinates: {survey.lat == null || survey.lng == null ? "unspecified" : `${survey.lat}, ${survey.lng}`}
            </div>
            <div>Distribution: {survey.distribution_mode}</div>
            <a className="text-indigo-500 underline" href={survey.share_path}>Open shareable form</a>
          </div>
        ))}
      </div>
    </div>
  );
}
