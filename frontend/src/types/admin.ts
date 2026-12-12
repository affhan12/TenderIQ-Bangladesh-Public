import type { ProfileStatus } from "./company";

export interface CompanyUserRow {
  userId: string;
  email: string;
  isActive: boolean;
  createdAt: string;
  companyId: string;
  companyName: string;
  profileStatus: ProfileStatus;
}

export interface CsvImportPreview {
  fileName: string;
  totalRows: number;
  validRows: number;
  duplicateIdsInFile: number;
  invalidRows: { row: number; reason: string }[];
  missingColumns: string[];
  sample: Record<string, string>[];
}

export interface CsvImportResult {
  inserted: number;
  updated: number;
  skipped: number;
}

export const REQUIRED_CSV_COLUMNS = [
  "tender_id",
  "tender_title",
  "organization",
  "category",
  "procurement_method",
  "publication_date",
  "closing_date",
] as const;
