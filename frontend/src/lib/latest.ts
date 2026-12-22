import { api } from "./api";

export async function latestAnalysis(): Promise<any | null> {
  const rows = await api<any[]>("/api/analyses");
  if (!rows.length) return null;
  return api(`/api/analyses/${rows[0].id}`);
}
