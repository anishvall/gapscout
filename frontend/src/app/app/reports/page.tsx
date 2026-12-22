"use client";

import { useEffect, useState } from "react";
import { api, download, API_URL, getToken } from "@/lib/api";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { RealPublicBanner } from "@/components/RealPublicBanner";

export default function ReportsPage() {
  const [analyses, setAnalyses] = useState<any[]>([]);
  useEffect(() => { api<any[]>("/api/analyses").then(setAnalyses).catch(() => undefined); }, []);

  async function openHtml(id: string) {
    const token = getToken();
    const res = await fetch(`${API_URL}/api/reports/${id}.html`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
    const html = await res.text();
    const w = window.open("", "_blank");
    if (w) {
      w.document.write(html);
      w.document.close();
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Market research reports</h1>
      <p className="text-sm text-[var(--muted)]">Print-ready HTML, PDF, Markdown, and JSON. Synthetic reports are labeled in every format. Real public geographic metrics are exported in a separate section.</p>
      <SyntheticBanner show={analyses.some((a) => a.is_synthetic)} />
      <RealPublicBanner />
      <div className="space-y-3">
        {analyses.map((a) => (
          <div key={a.id} className="card flex flex-wrap items-center justify-between gap-3 p-4">
            <div>
              <div className="font-medium">{a.name}</div>
              <div className="text-sm text-[var(--muted)]">{a.record_count} records</div>
            </div>
            <div className="flex flex-wrap gap-2 text-sm">
              <button className="rounded-lg border border-[var(--border)] px-3 py-1" onClick={() => openHtml(a.id)}>HTML</button>
              <button className="rounded-lg border border-[var(--border)] px-3 py-1" onClick={() => download(`/api/reports/${a.id}.pdf`, `gapscout-${a.id}.pdf`)}>PDF</button>
              <button className="rounded-lg border border-[var(--border)] px-3 py-1" onClick={() => download(`/api/reports/${a.id}.md`, `gapscout-${a.id}.md`)}>Markdown</button>
              <button className="rounded-lg border border-[var(--border)] px-3 py-1" onClick={() => download(`/api/reports/${a.id}.json`, `gapscout-${a.id}.json`)}>JSON</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
