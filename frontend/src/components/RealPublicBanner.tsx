export function RealPublicBanner({ show = true }: { show?: boolean }) {
  if (!show) return null;
  return (
    <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-3 text-sm text-emerald-950 dark:border-emerald-400/60 dark:bg-emerald-950 dark:text-emerald-50">
      <strong>Real public data.</strong> Population, income, boundaries, and competitor locations come from
      Census Bureau and Overture Maps public datasets. These figures are not consumer reviews and are stored
      separately from synthetic demonstration reviews.
    </div>
  );
}
