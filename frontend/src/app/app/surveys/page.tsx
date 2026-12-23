"use client";

import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function SurveysPage() {
  const [surveys, setSurveys] = useState<any[]>([]);
  const [title, setTitle] = useState("San Jose local service feedback");
  const [industry, setIndustry] = useState("any");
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
      await api("/api/consumer/surveys", {
        method: "POST",
        body: JSON.stringify({ title, industry, city: "San Jose" }),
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
        <button className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Create survey</button>
      </form>
      {error && <p className="text-sm text-red-500">{error}</p>}
      <div className="space-y-3">
        {surveys.map((survey) => (
          <div key={survey.id} className="card space-y-1 p-4 text-sm">
            <div className="font-medium">{survey.title}</div>
            <div>Industry: {survey.industry} · City: {survey.city || "unspecified"}</div>
            <div>Distribution: {survey.distribution_mode}</div>
            <a className="text-indigo-500 underline" href={survey.share_path}>Open shareable form</a>
          </div>
        ))}
      </div>
    </div>
  );
}
