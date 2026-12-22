export function SyntheticBanner({ show }: { show?: boolean }) {
  if (!show) return null;
  return (
    <div className="rounded-lg border border-orange-300 bg-orange-50 px-4 py-3 text-sm text-orange-950 dark:border-orange-400/60 dark:bg-orange-950 dark:text-orange-50">
      <strong>Synthetic data.</strong> This view uses GapScout demonstration reviews, businesses, scores, and estimates.
      These are not real consumer records or verified market outcomes.
    </div>
  );
}
