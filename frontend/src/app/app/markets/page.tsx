"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { DynamicMap } from "@/components/DynamicMap";
import { SyntheticBanner } from "@/components/SyntheticBanner";
import { RealPublicBanner } from "@/components/RealPublicBanner";
import { StatusBadge } from "@/components/StatusBadge";
import { CITIES, INDUSTRIES } from "@/lib/catalog";
import { preferredDatasetId } from "@/lib/datasets";

type Market = {
  city: string;
  population: number | null;
  population_density_per_sq_mi: number | null;
  median_household_income: number | null;
  median_household_income_topcoded?: boolean;
  median_age: number | null;
  population_growth_pct: number | null;
  population_growth_vintages?: { latest: string; prior: string; note: string };
  overture_business_count?: number;
  broad_mapped_provider_count?: number;
  direct_competitor_count?: number;
  business_density_per_sq_mi: number | null;
  businesses_per_10k_residents: number | null;
  area_sq_mi: number | null;
  data_origin: string;
};

export default function MarketsPage() {
  const [datasets, setDatasets] = useState<any[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [city, setCity] = useState("San Jose");
  const [industry, setIndustry] = useState("any");
  const [zip, setZip] = useState("");
  const [radius, setRadius] = useState("");
  const [intel, setIntel] = useState<any>(null);
  const [layer, setLayer] = useState<"real_public" | "review_dataset">("real_public");
  const [reviewPoints, setReviewPoints] = useState<any[]>([]);
  const [realPoints, setRealPoints] = useState<any[]>([]);
  const [market, setMarket] = useState<Market | null>(null);
  const [industryStats, setIndustryStats] = useState<any[]>([]);
  const [boundary, setBoundary] = useState<any>(null);
  const [footer, setFooter] = useState<string[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api<any[]>("/api/datasets").then((rows) => {
      setDatasets(rows);
      const preferred = preferredDatasetId(rows);
      if (preferred) setDatasetId(preferred);
    }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({ city, industry });
    if (zip) params.set("zip_code", zip);
    if (radius) params.set("radius_miles", radius);
    setIntel(null);
    setMarket(null);
    api<any>(`/api/geo/intelligence?${params.toString()}`)
      .then((res) => {
        if (cancelled) return;
        setIntel(res);
        setMarket(res.market);
        setBoundary(res.boundary || null);
        setFooter(res.attribution_footer || res.provenance?.attribution_footer || []);
      })
      .catch((e) => { if (!cancelled) setError(e.message); });
    api<any>(`/api/geo/markets/${encodeURIComponent(city)}`)
      .then((res) => { if (!cancelled) setIndustryStats(res.industry_stats || []); })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [city, industry, zip, radius]);

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({ city, industry, limit: "400" });
    if (zip) params.set("zip_code", zip);
    if (radius) params.set("radius_miles", radius);
    setRealPoints([]);
    api<any>(`/api/geo/competitors?${params.toString()}`)
      .then((res) => {
        if (cancelled) return;
        setRealPoints(
          (res.competitors || [])
            .filter((r: any) => r.lat && r.lng)
            .map((r: any) => ({ ...r, id: r.overture_id, data_origin: "real_public", is_synthetic: false })),
        );
      })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [city, industry, zip, radius]);

  useEffect(() => {
    if (!datasetId) return;
    const params = new URLSearchParams();
    if (city) params.set("city", city);
    if (industry) params.set("industry", industry);
    api<any[]>(`/api/datasets/${datasetId}/businesses?${params.toString()}`)
      .then((rows) => setReviewPoints(rows.filter((r) => r.lat && r.lng)))
      .catch((e) => setError(e.message));
  }, [datasetId, city, industry]);

  const synthetic = datasets.find((d) => d.id === datasetId)?.is_synthetic;
  const points = layer === "real_public" ? realPoints : reviewPoints;
  const selectedStat = industry === "any" ? null : industryStats.find((s) => s.industry === industry);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">Geographic market explorer</h1>
        <StatusBadge status="Real public data" />
      </div>
      <RealPublicBanner />
      {layer === "review_dataset" ? <SyntheticBanner show={synthetic} /> : null}
      <div className="flex flex-wrap gap-3">
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={layer} onChange={(e) => setLayer(e.target.value as "real_public" | "review_dataset")}>
          <option value="real_public">Real public competitors (Overture)</option>
          <option value="review_dataset">Review-dataset businesses</option>
        </select>
        {layer === "review_dataset" ? (
          <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
            {datasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        ) : null}
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={city} onChange={(e) => setCity(e.target.value)}>
          {CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={industry} onChange={(e) => setIndustry(e.target.value)}>
          {INDUSTRIES.map((i) => <option key={i.slug} value={i.slug}>{i.label}</option>)}
        </select>
        <input className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={zip} onChange={(e) => setZip(e.target.value)} placeholder="ZIP / ZCTA" />
        <input className="rounded-lg border border-[var(--border)] bg-transparent px-3 py-2" value={radius} onChange={(e) => setRadius(e.target.value)} placeholder="Radius miles" />
      </div>
      {intel?.geographic_scope ? (
        <p className="text-sm text-[var(--muted)]">
          Scope {intel.geographic_scope.scope_type}
          {intel.geographic_scope.radius_miles ? ` · ${intel.geographic_scope.radius_miles} miles` : ""}
          {intel.geographic_scope.zip_code ? ` · ZIP ${intel.geographic_scope.zip_code}` : ""}
          {" · "}denominator {intel.geographic_scope.denominator_scope}
          {" · "}{intel.geographic_scope.exact ? "exact" : "estimated or unavailable"}
          {intel.population_methodology?.uncertainty_note ? ` · ${intel.population_methodology.uncertainty_note}` : ""}
        </p>
      ) : null}
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      {!market && !error ? <p className="text-sm text-[var(--muted)]">Loading scoped geographic intelligence…</p> : null}
      {market ? (
        <div className="grid gap-4 md:grid-cols-4">
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Population</div><div className="text-2xl font-semibold">{market.population?.toLocaleString() ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Density / sq mi</div><div className="text-2xl font-semibold">{market.population_density_per_sq_mi ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Median household income</div><div className="text-2xl font-semibold">{market.median_household_income ? `$${market.median_household_income.toLocaleString()}` : "Unavailable"}</div>{market.median_household_income_topcoded ? <div className="text-xs text-[var(--muted)]">ACS top-coded</div> : null}</div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Median age</div><div className="text-2xl font-semibold">{market.median_age ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Population growth</div><div className="text-2xl font-semibold">{market.population_growth_pct == null ? "Unavailable" : `${market.population_growth_pct}%`}</div><div className="text-xs text-[var(--muted)]">{market.population_growth_vintages ? `${market.population_growth_vintages.prior} → ${market.population_growth_vintages.latest}` : "Not available for this scope"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Broad mapped providers</div><div className="text-2xl font-semibold">{(market.broad_mapped_provider_count ?? market.overture_business_count)?.toLocaleString?.() ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Qualified direct competitors</div><div className="text-2xl font-semibold">{market.direct_competitor_count?.toLocaleString?.() ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Business density / sq mi</div><div className="text-2xl font-semibold">{market.business_density_per_sq_mi ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Businesses / 10k residents</div><div className="text-2xl font-semibold">{market.businesses_per_10k_residents ?? "Unavailable"}</div></div>
        </div>
      ) : null}
      {selectedStat ? (
        <div className="card p-5 text-sm">
          <h2 className="font-medium">{selectedStat.industry_label} supply</h2>
          <p className="mt-2">Citywide broad mapped providers: {selectedStat.broad_mapped_provider_count ?? selectedStat.overture_count} · qualified direct competitors: {selectedStat.direct_competitor_count ?? "Unavailable"} · catalog-ZIP ZBP establishments: {selectedStat.zbp_catalog_zip_count} · county CBP: {selectedStat.cbp_county_count ?? "Unavailable"}</p>
          <p className="text-[var(--muted)]">Citywide relationships: direct {selectedStat.relationship_breakdown?.direct_competitor ?? 0}, close substitute {selectedStat.relationship_breakdown?.close_substitute ?? 0}, indirect {selectedStat.relationship_breakdown?.indirect_competitor ?? 0}, adjacent {selectedStat.relationship_breakdown?.adjacent_industry ?? 0}</p>
          <p className="text-[var(--muted)]">{selectedStat.businesses_per_10k_residents} businesses per 10,000 residents. {selectedStat.naics_note || ""}</p>
        </div>
      ) : null}
      <p className="text-sm text-[var(--muted)]">
        {points.length} {layer === "real_public" ? "real public locations" : "review-dataset businesses"} in view
        {layer === "real_public" ? " (map preview capped; totals above follow the selected geographic scope)" : ""}.
        Map tiles © OpenStreetMap. Boundaries © U.S. Census Bureau. No paid Mapbox token required.
      </p>
      <DynamicMap points={points} boundary={boundary} />
      {industryStats.length ? (
        <div className="card overflow-x-auto p-5">
          <h2 className="mb-3 font-medium">Citywide industry-specific business counts</h2>
          <p className="mb-3 text-xs text-[var(--muted)]">This table stays city-scoped. The cards above follow the selected ZIP or radius.</p>
          <table className="w-full text-left text-sm">
            <thead><tr className="text-[var(--muted)]"><th className="py-2">Industry</th><th>Broad mapped</th><th>Direct competitors</th><th>ZBP catalog ZIPs</th><th>County CBP</th><th>Per 10k residents</th></tr></thead>
            <tbody>
              {industryStats.map((s) => (
                <tr key={s.industry} className="border-t border-[var(--border)]">
                  <td className="py-2">{s.industry_label}</td>
                  <td>{s.broad_mapped_provider_count ?? s.overture_count}</td>
                  <td>{s.direct_competitor_count ?? "Unavailable"}</td>
                  <td>{s.zbp_catalog_zip_count}</td>
                  <td>{s.cbp_county_count ?? "Unavailable"}</td>
                  <td>{s.businesses_per_10k_residents ?? "Unavailable"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {intel?.data_quality ? (
        <div className="card p-5 text-sm">
          <h2 className="font-medium">Data quality</h2>
          <p className="mt-2">Duplicate candidates: {intel.data_quality.duplicate_candidate_count} · unknown operating status: {intel.data_quality.unknown_operating_status_count} · missing coordinates: {intel.data_quality.missing_coordinates_count}</p>
          <p className="text-[var(--muted)]">Classification confidence: high {intel.data_quality.classification_confidence_distribution?.high ?? 0}, medium {intel.data_quality.classification_confidence_distribution?.medium ?? 0}, low {intel.data_quality.classification_confidence_distribution?.low ?? 0}</p>
          <p className="text-[var(--muted)]">Relationships: direct {intel.relationship_breakdown?.direct_competitor ?? 0}, close substitute {intel.relationship_breakdown?.close_substitute ?? 0}, indirect {intel.relationship_breakdown?.indirect_competitor ?? 0}, adjacent {intel.relationship_breakdown?.adjacent_industry ?? 0}, unclassified {intel.relationship_breakdown?.unclassified ?? 0}</p>
        </div>
      ) : null}
      <div className="card p-5 text-xs text-[var(--muted)]">
        {footer.map((line) => <p key={line}>{line}</p>)}
      </div>
    </div>
  );
}
