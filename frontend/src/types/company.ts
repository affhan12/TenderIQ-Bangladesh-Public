import type { Domain } from "./tender";

export type ProfileStatus = "incomplete" | "complete";

export interface CompanyProject {
  id: string;
  title: string;
  domainId: Domain;
  contractValueBdt: number;
  endDate: string;
}

export interface CompanyFinancial {
  id: string;
  fiscalYear: string;
  turnoverBdt: number;
  liquidAssetsBdt: number;
  dataStatus: "self_reported";
}

export type CredentialType = "trade_licence" | "tax_certificate" | "vat_registration" | "certification";

export interface CompanyCredential {
  id: string;
  credentialType: CredentialType;
  name: string;
  issueDate: string;
  expiryDate: string | null;
  proofStatus: "self_reported" | "uploaded";
}

export interface Company {
  id: string;
  legalName: string;
  companyType: string;
  district: string;
  yearEstablished: number | null;
  profileStatus: ProfileStatus;
  domains: Domain[];
  projects: CompanyProject[];
  financials: CompanyFinancial[];
  credentials: CompanyCredential[];
  /** Administrator verification of the trade licence and TIN (absent in demo data = verified). */
  verification?: CompanyVerification;
}

export type VerificationStatus = "unverified" | "pending" | "verified" | "rejected";
export type DocumentReviewStatus = "pending" | "approved" | "rejected";

export interface RequiredDocumentState {
  purpose: FilePurpose;
  label: string;
  state: "missing" | DocumentReviewStatus;
  note: string | null;
}

export interface CompanyVerification {
  status: VerificationStatus;
  required: RequiredDocumentState[];
  message: string;
}

export interface CompanyVerificationRow {
  companyId: string;
  legalName: string;
  companyType: string;
  district: string;
  email: string | null;
  registeredAt: string;
  verification: CompanyVerification;
  documents: CompanyFile[];
}

export type CompanyDetailsUpdate = Pick<Company, "legalName" | "companyType" | "district" | "yearEstablished" | "domains">;

export type FilePurpose =
  | "trade_licence"
  | "tax_certificate"
  | "vat_registration"
  | "certification"
  | "financial_statement"
  | "experience_certificate"
  | "other";

export interface CompanyFile {
  id: string;
  filePurpose: FilePurpose;
  fileName: string;
  sizeBytes: number;
  uploadedAt: string;
  reviewStatus?: DocumentReviewStatus;
  reviewNote?: string | null;
  reviewedAt?: string | null;
}

export const FILE_PURPOSE_LABELS: Record<FilePurpose, string> = {
  trade_licence: "Trade licence",
  tax_certificate: "Tax (TIN) certificate",
  vat_registration: "VAT registration",
  certification: "Certification",
  financial_statement: "Audited financial statement",
  experience_certificate: "Experience / completion certificate",
  other: "Other supporting document",
};

export const CREDENTIAL_TYPE_LABELS: Record<CredentialType, string> = {
  trade_licence: "Trade licence",
  tax_certificate: "Tax (TIN) certificate",
  vat_registration: "VAT registration",
  certification: "Certification",
};

export const COMPANY_TYPES = [
  "Proprietorship",
  "Partnership",
  "Private Limited Company",
  "Public Limited Company",
  "Joint Venture",
] as const;

export const DISTRICTS = [
  "Dhaka", "Chattogram", "Gazipur", "Narayanganj", "Khulna", "Rajshahi", "Sylhet", "Barishal",
  "Rangpur", "Mymensingh", "Cumilla", "Bogura", "Jashore", "Cox's Bazar", "Noakhali", "Tangail",
] as const;
