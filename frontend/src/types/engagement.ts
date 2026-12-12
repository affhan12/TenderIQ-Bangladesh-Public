import type { Tender } from "./tender";
import type { TrackedTender } from "./tracking";

/** "Recommended for you": a transparent points ranking, not a prediction of winning. */
export interface Recommendation {
  tender: Tender;
  score: number;
  reasons: string[];
}

export interface NewTenders {
  count: number;
  since: string;
  items: TrackedTender["tender"][];
}

export interface LabelAuditItem {
  tenderId: string;
  egpTenderId: string;
  title: string;
  organization: string;
  portalCategory: string;
}

export type LabelAuditSource = "rule" | "portal" | "any";

export interface SourceAccuracy {
  source: string;
  audited: number;
  exact: number;
  overlap: number;
  exactRate: number | null;
  overlapRate: number | null;
}

export interface DomainAccuracy {
  domain: string;
  systemCount: number;
  precision: number | null;
  adminCount: number;
  recall: number | null;
}

export interface LabelAuditSummary {
  audited: number;
  bySource: SourceAccuracy[];
  byDomain: DomainAccuracy[];
  noneFits: number;
  note: string;
}
