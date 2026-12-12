import type { Tender } from "./tender";

export const TRACKING_STATUSES = ["saved", "preparing", "submitted", "won", "lost"] as const;
export type TrackingStatus = (typeof TRACKING_STATUSES)[number];

export interface TrackedTender {
  id: string;
  tenderId: string;
  tender: Pick<Tender, "id" | "egpTenderId" | "title" | "organization" | "closingAt" | "status" | "domains">;
  status: TrackingStatus;
  updatedAt: string;
}

export const TRACKING_STATUS_LABELS: Record<TrackingStatus, string> = {
  saved: "Saved",
  preparing: "Preparing bid",
  submitted: "Submitted (on e-GP)",
  won: "Won",
  lost: "Lost",
};

/** Bid preparation checklist. TenderIQ never submits bids; offers are submitted on e-GP. */
export interface ChecklistItem {
  key: string;
  label: string;
  done: boolean;
  /** Worked out by TenderIQ (profile, documents, eligibility) instead of ticked by the company. */
  auto: boolean;
  hint?: string | null;
  detail?: string | null;
  fix?: "profile" | "documents" | "eligibility" | null;
}

export interface BidChecklist {
  tender: TrackedTender["tender"];
  hoursLeft: number;
  trackingId: string | null;
  trackingStatus: TrackingStatus | null;
  items: ChecklistItem[];
  done: number;
  total: number;
}

export interface DeadlineAlert {
  trackingId: string;
  status: TrackingStatus;
  hoursLeft: number;
  tender: TrackedTender["tender"];
}
