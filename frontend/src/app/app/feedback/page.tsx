"use client";

import { FormEvent, useState } from "react";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

const FIELDS = [
  "text",
  "rating",
  "date",
  "city",
  "state",
  "postal_code",
  "latitude",
  "longitude",
  "business_name",
  "category",
  "source_platform",
  "verified_purchase",
  "repeat_customer",
  "order_value",
  "external_id",
];

export default function FeedbackUploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [inspect, setInspect] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState("");
  const [declaration, setDeclaration] = useState({
    rights_holder_attestation: false,
    commercial_processing_permitted: false,
    ai_analysis_permitted: false,
    legal_basis: "Merchant owns or is licensed to analyze these customer records.",
    declarant_name: "",
    declarant_organization: "",
    declared_at: new Date().toISOString(),
  });

  async function onInspect(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    const body = new FormData();
    body.append("file", file);
    try {
      const data = await api<any>("/api/consumer/uploads/inspect", { method: "POST", body });
      setInspect(data);
      const next: Record<string, string> = {};
      for (const field of FIELDS) next[field] = data.suggested_mapping?.[field] || "";
      setMapping(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Inspect failed");
    }
  }

  async function onUpload(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setError("");
    const body = new FormData();
    body.append("file", file);
    body.append("mapping", JSON.stringify(mapping));
    body.append("rights_declaration", JSON.stringify({ ...declaration, declared_at: new Date().toISOString() }));
    body.append("redact_pii", "true");
    body.append("city", "San Jose");
    try {
      setResult(await api("/api/consumer/uploads", { method: "POST", body }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Authorized customer feedback</h1>
        <StatusBadge status="Fully implemented and tested" />
      </div>
      <p className="text-sm text-[var(--muted)]">
        Upload CSV, JSON, XLSX, or XLS exports you are authorized to analyze. PII redaction is on by default.
        Records without a valid commercial rights declaration stay commercially ineligible.
      </p>
      <form onSubmit={onInspect} className="card space-y-3 p-5">
        <input type="file" accept=".csv,.json,.xlsx,.xls" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        <button className="rounded-lg border border-[var(--border)] px-4 py-2">Inspect columns</button>
      </form>
      {inspect && (
        <form onSubmit={onUpload} className="card space-y-4 p-5">
          <p className="text-sm">{inspect.row_count} rows detected. Override the suggested mapping if needed.</p>
          <div className="grid gap-2 md:grid-cols-2">
            {FIELDS.map((field) => (
              <label key={field} className="text-sm">
                {field}
                <select
                  className="mt-1 w-full rounded border border-[var(--border)] bg-transparent px-2 py-1"
                  value={mapping[field] || ""}
                  onChange={(e) => setMapping({ ...mapping, [field]: e.target.value })}
                >
                  <option value="">Unmapped</option>
                  {(inspect.columns || []).map((col: string) => (
                    <option key={col} value={col}>{col}</option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <div className="space-y-2 text-sm">
            <label className="flex gap-2"><input type="checkbox" checked={declaration.rights_holder_attestation} onChange={(e) => setDeclaration({ ...declaration, rights_holder_attestation: e.target.checked })} /> I am the rights holder or an authorized licensee.</label>
            <label className="flex gap-2"><input type="checkbox" checked={declaration.commercial_processing_permitted} onChange={(e) => setDeclaration({ ...declaration, commercial_processing_permitted: e.target.checked })} /> Commercial processing is permitted.</label>
            <label className="flex gap-2"><input type="checkbox" checked={declaration.ai_analysis_permitted} onChange={(e) => setDeclaration({ ...declaration, ai_analysis_permitted: e.target.checked })} /> AI analysis is permitted.</label>
            <input className="w-full rounded border border-[var(--border)] bg-transparent px-2 py-1" placeholder="Declarant name" value={declaration.declarant_name} onChange={(e) => setDeclaration({ ...declaration, declarant_name: e.target.value })} />
            <input className="w-full rounded border border-[var(--border)] bg-transparent px-2 py-1" placeholder="Organization" value={declaration.declarant_organization} onChange={(e) => setDeclaration({ ...declaration, declarant_organization: e.target.value })} />
            <input className="w-full rounded border border-[var(--border)] bg-transparent px-2 py-1" placeholder="Legal / consent basis" value={declaration.legal_basis} onChange={(e) => setDeclaration({ ...declaration, legal_basis: e.target.value })} />
          </div>
          <button className="rounded-lg bg-indigo-600 px-4 py-2 text-white">Ingest authorized feedback</button>
        </form>
      )}
      {error && <p className="text-sm text-red-500">{error}</p>}
      {result && (
        <div className="card space-y-2 p-5 text-sm">
          <div>Accepted: {result.accepted_count}</div>
          <div>Duplicates skipped: {result.duplicate_count}</div>
          <div>Commercially ineligible: {result.commercially_ineligible_count}</div>
          <div>PII redactions: {JSON.stringify(result.privacy_redaction_counts)}</div>
          <div>Geo exclusions: {JSON.stringify(result.geo_excluded)}</div>
        </div>
      )}
    </div>
  );
}
