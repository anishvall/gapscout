import Link from "next/link";
import { StatusBadge } from "@/components/StatusBadge";

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="text-xl font-semibold">GapScout</div>
        <div className="flex gap-3 text-sm">
          <Link href="/login" className="rounded-lg px-3 py-2">Sign in</Link>
          <Link href="/register" className="rounded-lg bg-indigo-600 px-3 py-2 text-white">Create account</Link>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 pb-20">
        <p className="mb-4 text-sm text-indigo-500">Bay Area MVP · local / private · not publicly deployed</p>
        <h1 className="max-w-3xl text-4xl font-semibold tracking-tight md:text-6xl">
          What does this market need that existing businesses are failing to provide?
        </h1>
        <p className="mt-6 max-w-2xl text-lg text-[var(--muted)]">
          GapScout analyzes authorized review datasets to surface underserved demand, competitor weaknesses,
          and ranked local opportunities. Every major finding links back to source records.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link href="/register" className="rounded-lg bg-indigo-600 px-5 py-3 text-white">Start a private workspace</Link>
          <Link href="/login" className="rounded-lg border border-[var(--border)] px-5 py-3">Sign in</Link>
        </div>
        <div className="mt-12 grid gap-4 md:grid-cols-3">
          {[
            ["Opportunity discovery", "Rank industries by demand, supply gaps, willingness to pay, and dissatisfaction."],
            ["Competitor weakness analyzer", "Compare businesses side by side using categorized complaints."],
            ["Evidence first", "Inspect the exact reviews, provenance, and explicit vs inferred tags."],
          ].map(([title, body]) => (
            <div key={title} className="card p-5">
              <h2 className="font-medium">{title}</h2>
              <p className="mt-2 text-sm text-[var(--muted)]">{body}</p>
            </div>
          ))}
        </div>
        <div className="card mt-10 p-5 text-sm">
          <div className="mb-2 font-medium">Current MVP status</div>
          <div className="flex flex-wrap gap-2">
            <StatusBadge status="Fully implemented and tested" />
            <StatusBadge status="Synthetic data" />
            <StatusBadge status="Simulated functionality" />
            <StatusBadge status="Planned functionality" />
          </div>
          <p className="mt-3 text-[var(--muted)]">
            The 1,200+ record Bay Area seed is synthetic demonstration data. Live Yelp/Google integrations,
            billing, and alerts are planned and are not part of this MVP.
          </p>
        </div>
      </main>
    </div>
  );
}
