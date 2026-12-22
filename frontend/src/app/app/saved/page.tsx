"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { SyntheticBanner } from "@/components/SyntheticBanner";

export default function SavedPage() {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { api<any[]>("/api/analyses/saved").then(setRows).catch(() => undefined); }, []);
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Saved analyses</h1>
      <SyntheticBanner show={rows.some((r) => r.is_synthetic)} />
      <div className="card p-5">
        <ul className="space-y-3 text-sm">
          {rows.map((r) => (
            <li key={r.id} className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div>
                <Link href={`/app/analyses/${r.analysis_id}`} className="font-medium underline">{r.name}</Link>
                <div className="text-[var(--muted)]">{r.city} · {r.industry} · {r.record_count} records</div>
              </div>
              <Link href={`/app/analyses/${r.analysis_id}`} className="text-indigo-500">Reopen</Link>
            </li>
          ))}
          {rows.length === 0 ? <li className="text-[var(--muted)]">No saved analyses yet.</li> : null}
        </ul>
      </div>
    </div>
  );
}
