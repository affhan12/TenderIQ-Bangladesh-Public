export type RequirementType =
  | "experience_years"
  | "similar_contract"
  | "turnover"
  | "liquid_assets"
  | "trade_licence"
  | "tax_certificate"
  | "vat_registration"
  | "certification";

export type ReviewStatus = "proposed" | "approved" | "edited" | "rejected";

export interface Requirement {
  id: string;
  tenderId: string;
  documentId: string;
  reqType: RequirementType;
  label: string;
  valueNum: number | null;
  sourcePage: number;
  sourceText: string;
  mandatory: boolean;
  reviewStatus: ReviewStatus;
}

export type DocumentStatus = "uploaded" | "extracting" | "extracted" | "failed";

export interface TenderDocument {
  id: string;
  tenderId: string;
  versionNo: number;
  fileName: string;
  sizeBytes: number;
  status: DocumentStatus;
  uploadedAt: string;
}

export interface RequirementUpdate {
  label?: string;
  valueNum?: number | null;
  mandatory?: boolean;
  reviewStatus: ReviewStatus;
}

export const REQUIREMENT_TYPE_LABELS: Record<RequirementType, string> = {
  experience_years: "Years in business",
  similar_contract: "Similar contract experience",
  turnover: "Average annual turnover",
  liquid_assets: "Liquid assets",
  trade_licence: "Valid trade licence",
  tax_certificate: "Tax (TIN) certificate",
  vat_registration: "VAT registration",
  certification: "Certification",
};
