export const DOMAINS = [
  "Construction & Civil Works",
  "Electrical & Power Equipment",
  "Hardware",
  "IT Services",
  "Industrial Machinery",
  "Medical Equipment",
  "Office Equipment & Furniture",
  "Pharmaceuticals & Medical Supplies",
  "Software",
  "Vehicles & Transportation",
  // Added 2026-12-06 for scraped tenders outside the original 10 (keyword rules only; the ML model knows the first 10).
  "Food & Dietary Supplies",
  "Agriculture & Livestock",
  "Water Supply & Sanitation",
  "Laboratory & Scientific Equipment",
  "Cleaning, Laundry & Facility Services",
  "Consultancy & Professional Services",
  "Education, Training & Sports",
  "Clothing, Uniforms & Textiles",
  "Printing & Publications",
] as const;

export type Domain = (typeof DOMAINS)[number];

/** Domains covered by preliminary eligibility matching: every domain since 6 Dec 2026 (IT Services and Software before). */
export const MATCHING_DOMAINS: readonly Domain[] = DOMAINS;

export type TenderStatus = "open" | "closed";

export type RequirementSetStatus =
  | "no_document"
  | "extracting"
  | "pending_review"
  | "complete";

export type DomainSource = "portal" | "rule" | "model" | "admin";

export interface TenderDomain {
  domain: Domain;
  source: DomainSource;
  score?: number;
}

export interface Tender {
  id: string;
  egpTenderId: string;
  title: string;
  organization: string;
  procurementMethod: string;
  tenderType: string;
  portalCategory: string;
  publishedAt: string;
  closingAt: string;
  status: TenderStatus;
  requirementSetStatus: RequirementSetStatus;
  domains: TenderDomain[];
}

export type TenderSort = "closing_soon" | "closing_asc" | "closing_desc" | "published_desc" | "title_asc";

export interface TenderQuery {
  q?: string;
  domain?: Domain | "";
  procurementMethod?: string;
  organization?: string;
  closingFrom?: string;
  closingTo?: string;
  status?: TenderStatus | "";
  sort?: TenderSort;
  page?: number;
  pageSize?: number;
}

export interface TenderFacets {
  procurementMethods: string[];
  organizations: string[];
}
