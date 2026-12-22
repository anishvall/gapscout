export type DatasetSummary = {
  id: string;
  name: string;
  record_count: number;
  is_synthetic?: boolean;
};

export function preferredDatasetId(rows: DatasetSummary[]): string {
  if (!rows.length) return "";
  return [...rows].sort((a, b) => b.record_count - a.record_count)[0].id;
}
