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
  overture_business_count: number;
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
    api<any>(`/api/geo/markets/${encodeURIComponent(city)}`)
      .then((res) => {
        setMarket(res.market);
        setIndustryStats(res.industry_stats || []);
        setBoundary(res.boundary || null);
        setFooter(res.provenance?.attribution_footer || []);
      })
      .catch((e) => setError(e.message));
  }, [city]);

  useEffect(() => {
    const params = new URLSearchParams({ city, industry, limit: "400" });
    api<any>(`/api/geo/competitors?${params.toString()}`)
      .then((res) =>
        setRealPoints(
          (res.competitors || [])
            .filter((r: any) => r.lat && r.lng)
            .map((r: any) => ({ ...r, id: r.overture_id, data_origin: "real_public", is_synthetic: false })),
        ),
      )
      .catch((e) => setError(e.message));
  }, [city, industry]);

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
      </div>
      {error ? <p className="text-sm text-red-500">{error}</p> : null}
      {market ? (
        <div className="grid gap-4 md:grid-cols-4">
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Population</div><div className="text-2xl font-semibold">{market.population?.toLocaleString() ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Density / sq mi</div><div className="text-2xl font-semibold">{market.population_density_per_sq_mi ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Median household income</div><div className="text-2xl font-semibold">{market.median_household_income ? `$${market.median_household_income.toLocaleString()}` : "Unavailable"}</div>{market.median_household_income_topcoded ? <div className="text-xs text-[var(--muted)]">ACS top-coded</div> : null}</div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Median age</div><div className="text-2xl font-semibold">{market.median_age ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Population growth</div><div className="text-2xl font-semibold">{market.population_growth_pct ?? "Unavailable"}%</div><div className="text-xs text-[var(--muted)]">{market.population_growth_vintages?.prior} → {market.population_growth_vintages?.latest}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Overture businesses, all mapped industries</div><div className="text-2xl font-semibold">{market.overture_business_count.toLocaleString()}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Business density / sq mi</div><div className="text-2xl font-semibold">{market.business_density_per_sq_mi ?? "Unavailable"}</div></div>
          <div className="card p-4"><div className="text-xs text-[var(--muted)]">Businesses / 10k residents</div><div className="text-2xl font-semibold">{market.businesses_per_10k_residents ?? "Unavailable"}</div></div>
        </div>
      ) : null}
      {selectedStat ? (
        <div className="card p-5 text-sm">
          <h2 className="font-medium">{selectedStat.industry_label} supply</h2>
          <p className="mt-2">Overture locations: {selectedStat.overture_count} · catalog-ZIP ZBP establishments: {selectedStat.zbp_catalog_zip_count} · county CBP: {selectedStat.cbp_county_count ?? "Unavailable"}</p>
          <p className="text-[var(--muted)]">{selectedStat.businesses_per_10k_residents} businesses per 10,000 residents. {selectedStat.naics_note || ""}</p>
        </div>
      ) : null}
      <p className="text-sm text-[var(--muted)]">
        {points.length} {layer === "real_public" ? "real public locations" : "review-dataset businesses"} in view
        {layer === "real_public" ? " (map preview capped; totals above use the full city count)" : ""}.
        Map tiles © OpenStreetMap. Boundaries © U.S. Census Bureau. No paid Mapbox token required.
      </p>
      <DynamicMap points={points} boundary={boundary} />
      {industryStats.length ? (
        <div className="card overflow-x-auto p-5">
          <h2 className="mb-3 font-medium">Industry-specific business counts</h2>
          <table className="w-full text-left text-sm">
            <thead><tr className="text-[var(--muted)]"><th className="py-2">Industry</th><th>Overture</th><th>ZBP catalog ZIPs</th><th>County CBP</th><th>Per 10k residents</th></tr></thead>
            <tbody>
              {industryStats.map((s) => (
                <tr key={s.industry} className="border-t border-[var(--border)]">
                  <td className="py-2">{s.industry_label}</td>
                  <td>{s.overture_count}</td>
                  <td>{s.zbp_catalog_zip_count}</td>
                  <td>{s.cbp_county_count ?? "Unavailable"}</td>
                  <td>{s.businesses_per_10k_residents ?? "Unavailable"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      <div className="card p-5 text-xs text-[var(--muted)]">
        {footer.map((line) => <p key={line}>{line}</p>)}
      </div>
    </div>
  );
}
