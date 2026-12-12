import { formatDate } from "@/lib/format";
import type { AwardDataInfo } from "@/types/award";

/** Contract values the way they are read in Bangladesh: "BDT 8.6 lakh", "BDT 1.25 crore". */
export function formatLakhCrore(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  if (n >= 1e7) return `BDT ${(n / 1e7).toFixed(2)} crore`;
  return `BDT ${(n / 1e5).toFixed(1)} lakh`;
}

export function awardDataSpan(data: AwardDataInfo): string {
  if (!data.totalAwards) return "No award data imported yet";
  const span = data.firstSigningDate && data.lastSigningDate ? `, contracts signed ${formatDate(data.firstSigningDate)} – ${formatDate(data.lastSigningDate)}` : "";
  return `${data.totalAwards.toLocaleString("en-IN")} e-GP contract awards${span}`;
}
