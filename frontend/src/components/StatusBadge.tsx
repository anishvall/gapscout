const COLORS: Record<string, string> = {
  "Fully implemented and tested": "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  "Implemented but untested": "bg-sky-500/15 text-sky-700 dark:text-sky-300",
  "Partially implemented": "bg-amber-500/15 text-amber-800 dark:text-amber-300",
  "Simulated functionality": "bg-violet-500/15 text-violet-700 dark:text-violet-300",
  "Synthetic data": "bg-orange-500/15 text-orange-800 dark:text-orange-300",
  "Real public data": "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300",
  "Planned functionality": "bg-zinc-500/15 text-zinc-700 dark:text-zinc-300",
};

export function StatusBadge({ status }: { status: string }) {
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ${COLORS[status] || COLORS["Planned functionality"]}`}>
      {status}
    </span>
  );
}
