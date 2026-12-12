import type { DocumentStatus, RequirementType } from "./requirement";
import type { Tender } from "./tender";

export type MatchLabel = "relevant" | "possibly_relevant" | "not_eligible";
export type CheckOutcome = "pass" | "fail" | "missing" | "unverified";

export interface MatchCheck {
  id: string;
  requirementId: string;
  requirementLabel: string;
  mandatory: boolean;
  outcome: CheckOutcome;
  companyEvidence: string;
  explanation: string;
  sourcePage: number;
}

export interface MatchResult {
  id: string;
  tenderId: string;
  tender: Pick<Tender, "id" | "egpTenderId" | "title" | "organization" | "closingAt" | "status" | "domains">;
  label: MatchLabel;
  computedAt: string;
  /** "self" when the company reviewed the requirements itself (not verified by an administrator). */
  basis?: "admin" | "self";
  summary?: string;
  checks: MatchCheck[];
}

export type EligibilityUnavailableReason =
  | "out_of_scope_domain"
  | "requirements_not_reviewed"
  | "tender_closed"
  | "company_not_verified";

export interface EligibilityAvailability {
  available: boolean;
  reason?: EligibilityUnavailableReason;
  message?: string;
  /** "admin" = administrator-reviewed requirements; "self" = requirements the company reviewed itself. */
  basis?: "admin" | "self" | null;
  /** The company may upload the tender PDF and review the requirements itself. */
  selfReviewPossible?: boolean;
}

export interface SelfReviewItem {
  requirementId: string;
  reqType: RequirementType;
  label: string;
  valueNum: number | null;
  sourcePage: number | null;
  sourceText: string;
  mandatory: boolean;
  adminStatus: string;
  decision: "approved" | "rejected" | null;
  companyValue: number | null;
  needsValue: boolean;
}

export interface SelfReview {
  tenderId: string;
  documentStatus: DocumentStatus | null;
  documentError: string | null;
  adminComplete: boolean;
  requested: boolean;
  items: SelfReviewItem[];
  ready: boolean;
}

export interface SelfReviewDecision {
  requirementId: string;
  decision: "approved" | "rejected";
  valueNum?: number | null;
}

export interface ReviewRequestRow {
  tender: MatchResult["tender"];
  requests: number;
  latestRequestAt: string;
  requirementSetStatus: string;
  hasDocument: boolean;
}
