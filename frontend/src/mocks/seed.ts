/**
 * DEMO DATA — used only when VITE_USE_MOCK_API=true.
 *
 * Tenders: a 460-row sample of the existing e-GP dataset (tender_list_bangladesh.csv),
 * produced by scripts/build_demo_data.py. Titles, organisations, categories, methods and
 * dates are real dataset values; nothing else about them is real.
 *
 * Companies, users, requirements, match results and activities below are illustrative
 * demo records. The requirements are NOT extracted from the real tender PDFs.
 */
import type { CompanyUserRow } from "@/types/admin";
import type { Activity } from "@/types/common";
import type { Company, CompanyFile } from "@/types/company";
import type { MatchResult } from "@/types/match";
import type { Requirement, TenderDocument } from "@/types/requirement";
import type { Domain, RequirementSetStatus, Tender } from "@/types/tender";
import type { TrackedTender } from "@/types/tracking";
import { DEMO_CREDENTIALS } from "./credentials";
import sample from "./data/tenders.sample.json";

interface SampleRow {
  egpTenderId: string;
  title: string;
  organization: string;
  portalCategory: string;
  domain: string;
  tenderType: string;
  procurementMethod: string;
  publishedAt: string;
  closingAt: string;
}

export interface DemoAccount {
  userId: string;
  email: string;
  passwordHash: string;
  role: "company_user" | "admin";
  companyId: string | null;
  isActive: boolean;
  createdAt: string;
}

export interface DemoState {
  version: number;
  tenders: Tender[];
  documents: TenderDocument[];
  requirements: Requirement[];
  companies: Company[];
  accounts: DemoAccount[];
  files: Record<string, CompanyFile[]>;
  matches: Record<string, MatchResult[]>;
  tracked: Record<string, TrackedTender[]>;
  /** company id -> tender id -> ticked manual checklist steps (demo mode only). */
  checklists?: Record<string, Record<string, string[]>>;
  companyActivities: Record<string, Activity[]>;
  adminActivities: Activity[];
  sessionUserId: string | null;
}

export const DEMO_VERSION = 3;

export { DEMO_CREDENTIALS };

function statusFor(closingAt: string): Tender["status"] {
  return new Date(closingAt).getTime() > Date.now() ? "open" : "closed";
}

export function buildSeed(hash: (s: string) => string): DemoState {
  const tenders: Tender[] = (sample as SampleRow[]).map((r) => ({
    id: `t_${r.egpTenderId}`,
    egpTenderId: r.egpTenderId,
    title: r.title,
    organization: r.organization,
    procurementMethod: r.procurementMethod,
    tenderType: r.tenderType,
    portalCategory: r.portalCategory,
    publishedAt: r.publishedAt,
    closingAt: r.closingAt,
    status: statusFor(r.closingAt),
    requirementSetStatus: "no_document",
    domains: [{ domain: r.domain as Domain, source: "portal" }],
  }));

  const setStatus = (egpId: string, s: RequirementSetStatus) => {
    const t = tenders.find((x) => x.egpTenderId === egpId);
    if (t) t.requirementSetStatus = s;
  };

  const doc = (egpId: string, n: number, file: string, status: TenderDocument["status"]): TenderDocument => ({
    id: `doc_${egpId}_${n}`,
    tenderId: `t_${egpId}`,
    versionNo: n,
    fileName: file,
    sizeBytes: 1_480_000 + n * 91_000,
    status,
    uploadedAt: "2026-11-12T11:20:00+06:00",
  });

  const documents: TenderDocument[] = [
    doc("1367183", 1, "ECL_Software_Tender_Document.pdf", "extracted"),
    doc("1369193", 1, "Police_HQ_LAN_Maintenance_TD.pdf", "extracted"),
    doc("1366673", 1, "SWTP_ERP_Module3_TD.pdf", "extracted"),
    doc("1365954", 1, "BPDB_Bulk_SMS_TD.pdf", "extracted"),
    doc("1367106", 1, "BTV_Editing_Software_TD.pdf", "extracting"),
  ];
  setStatus("1367183", "complete");
  setStatus("1369193", "complete");
  setStatus("1366673", "complete");
  setStatus("1365954", "pending_review");
  setStatus("1367106", "extracting");

  let rq = 0;
  const req = (
    egpId: string,
    reqType: Requirement["reqType"],
    label: string,
    valueNum: number | null,
    sourcePage: number,
    sourceText: string,
    reviewStatus: Requirement["reviewStatus"],
    mandatory = true,
  ): Requirement => ({
    id: `req_${++rq}`,
    tenderId: `t_${egpId}`,
    documentId: `doc_${egpId}_1`,
    reqType,
    label,
    valueNum,
    sourcePage,
    sourceText,
    mandatory,
    reviewStatus,
  });

  const requirements: Requirement[] = [
    req("1367183", "experience_years", "At least 5 years in business", 5, 12, "The bidder shall have a minimum of 5 (five) years of general experience…", "approved"),
    req("1367183", "similar_contract", "At least 1 similar software contract of BDT 50,00,000 or more", 5_000_000, 13, "…completed at least one (1) contract of similar nature with value not less than Tk. 50.00 lac…", "approved"),
    req("1367183", "turnover", "Average annual turnover of BDT 2,00,00,000 or more", 20_000_000, 13, "Minimum average annual turnover of Tk. 2.00 crore in the last 3 years…", "approved"),
    req("1367183", "trade_licence", "Valid trade licence", null, 11, "Up-to-date trade licence…", "approved"),
    req("1367183", "tax_certificate", "Valid TIN certificate", null, 11, "TIN certificate…", "approved"),
    req("1367183", "vat_registration", "VAT registration certificate", null, 11, "VAT registration (BIN) certificate…", "approved"),

    req("1369193", "experience_years", "At least 3 years in business", 3, 9, "Minimum 3 (three) years experience in IT network services…", "approved"),
    req("1369193", "similar_contract", "At least 1 IT services contract of BDT 30,00,000 or more", 3_000_000, 10, "…similar LAN / network maintenance contract of at least Tk. 30.00 lac…", "approved"),
    req("1369193", "liquid_assets", "Liquid assets of BDT 50,00,000 or more", 5_000_000, 10, "Liquid assets / working capital not less than Tk. 50.00 lac…", "approved"),
    req("1369193", "certification", "ISO/IEC 27001 certification", null, 11, "The bidder shall possess valid ISO/IEC 27001 certification…", "edited"),
    req("1369193", "trade_licence", "Valid trade licence", null, 9, "Up-to-date trade licence…", "approved"),

    req("1366673", "experience_years", "At least 7 years in business", 7, 15, "General experience of at least 7 years…", "approved"),
    req("1366673", "turnover", "Average annual turnover of BDT 10,00,00,000 or more", 100_000_000, 16, "Average annual turnover of Tk. 10.00 crore…", "approved"),
    req("1366673", "similar_contract", "At least 1 ERP contract of BDT 1,00,00,000 or more", 10_000_000, 16, "…at least one ERP implementation of Tk. 1.00 crore…", "approved"),
    req("1366673", "trade_licence", "Valid trade licence", null, 14, "Up-to-date trade licence…", "approved"),

    req("1365954", "experience_years", "At least 3 years in business", 3, 8, "Minimum 3 years of experience in bulk SMS / telecom services…", "proposed"),
    req("1365954", "similar_contract", "At least 1 bulk SMS contract of BDT 20,00,000 or more", 2_000_000, 8, "…one similar contract of minimum Tk. 20.00 lac…", "proposed"),
    req("1365954", "turnover", "Average annual turnover of BDT 1,50,00,000 or more", 15_000_000, 9, "Average annual turnover Tk. 1.50 crore…", "proposed"),
    req("1365954", "vat_registration", "VAT registration certificate", null, 7, "VAT registration certificate…", "proposed"),
    req("1365954", "certification", "BTRC bulk SMS licence", null, 7, "Valid licence from BTRC for bulk SMS services…", "proposed"),
  ];

  const company: Company = {
    id: "co_demo",
    legalName: "Demo Softworks Ltd. (demo company)",
    companyType: "Private Limited Company",
    district: "Dhaka",
    yearEstablished: 2016,
    profileStatus: "complete",
    domains: ["IT Services", "Software"],
    projects: [
      { id: "prj_1", title: "Accounting software for a district office (demo)", domainId: "Software", contractValueBdt: 8_500_000, endDate: "2025-06-30" },
      { id: "prj_2", title: "LAN upgrade and support (demo)", domainId: "IT Services", contractValueBdt: 4_200_000, endDate: "2024-12-15" },
    ],
    financials: [
      { id: "fin_1", fiscalYear: "2023-24", turnoverBdt: 32_000_000, liquidAssetsBdt: 8_000_000, dataStatus: "self_reported" },
      { id: "fin_2", fiscalYear: "2024-25", turnoverBdt: 38_000_000, liquidAssetsBdt: 9_500_000, dataStatus: "self_reported" },
    ],
    credentials: [
      { id: "cr_1", credentialType: "trade_licence", name: "Trade licence (DNCC)", issueDate: "2025-07-01", expiryDate: "2027-06-30", proofStatus: "uploaded" },
      { id: "cr_2", credentialType: "tax_certificate", name: "TIN certificate", issueDate: "2016-03-10", expiryDate: null, proofStatus: "uploaded" },
      { id: "cr_3", credentialType: "vat_registration", name: "VAT registration (BIN)", issueDate: "2016-04-02", expiryDate: null, proofStatus: "self_reported" },
    ],
  };

  const others: { name: string; email: string; active: boolean; status: Company["profileStatus"] }[] = [
    { name: "Example Networks Ltd. (demo)", email: "ops@example-networks.test", active: true, status: "complete" },
    { name: "Sample Digital Solutions (demo)", email: "info@sample-digital.test", active: true, status: "incomplete" },
    { name: "Test Systems Bangladesh (demo)", email: "admin@test-systems.test", active: false, status: "complete" },
    { name: "Placeholder IT Services (demo)", email: "contact@placeholder-it.test", active: true, status: "incomplete" },
  ];

  const companies: Company[] = [
    company,
    ...others.map((o, i) => ({
      id: `co_${i + 2}`,
      legalName: o.name,
      companyType: "Private Limited Company",
      district: ["Dhaka", "Chattogram", "Gazipur", "Sylhet"][i] ?? "Dhaka",
      yearEstablished: 2012 + i,
      profileStatus: o.status,
      domains: ["Software"] as Domain[],
      projects: [],
      financials: [],
      credentials: [],
    })),
  ];

  const accounts: DemoAccount[] = [
    {
      userId: "u_demo",
      email: DEMO_CREDENTIALS.company.email,
      passwordHash: hash(DEMO_CREDENTIALS.company.password),
      role: "company_user",
      companyId: "co_demo",
      isActive: true,
      createdAt: "2026-11-02T10:00:00+06:00",
    },
    {
      userId: "u_admin",
      email: DEMO_CREDENTIALS.admin.email,
      passwordHash: hash(DEMO_CREDENTIALS.admin.password),
      role: "admin",
      companyId: null,
      isActive: true,
      createdAt: "2026-11-01T09:00:00+06:00",
    },
    ...others.map((o, i) => ({
      userId: `u_${i + 2}`,
      email: o.email,
      passwordHash: hash(`Example@${i + 2}000`),
      role: "company_user" as const,
      companyId: `co_${i + 2}`,
      isActive: o.active,
      createdAt: `2026-11-0${i + 3}T12:00:00+06:00`,
    })),
  ];

  const files: Record<string, CompanyFile[]> = {
    co_demo: [
      { id: "file_1", filePurpose: "trade_licence", fileName: "trade_licence_2025-26.pdf", sizeBytes: 412_000, uploadedAt: "2026-11-03T15:10:00+06:00" },
      { id: "file_2", filePurpose: "tax_certificate", fileName: "tin_certificate.pdf", sizeBytes: 188_000, uploadedAt: "2026-11-03T15:12:00+06:00" },
    ],
  };

  const brief = (egpId: string) => {
    const t = tenders.find((x) => x.egpTenderId === egpId);
    return t ? { tenderId: t.id, title: t.title } : null;
  };

  const trackedSeed: TrackedTender[] = [];
  for (const [egpId, status, at] of [
    ["1367183", "preparing", "2026-11-13T10:30:00+06:00"],
    ["1365954", "saved", "2026-11-12T16:00:00+06:00"],
  ] as const) {
    const t = tenders.find((x) => x.egpTenderId === egpId);
    if (t)
      trackedSeed.push({
        id: `trk_${egpId}`,
        tenderId: t.id,
        tender: pickTender(t),
        status,
        updatedAt: at,
      });
  }

  const ecl = brief("1367183");
  const erp = brief("1366673");
  const companyActivities: Activity[] = [
    { id: "act_1", kind: "tracking_updated", message: `Status set to "Preparing bid" for ${ecl?.title.slice(0, 60) ?? "a tender"}…`, at: "2026-11-13T10:30:00+06:00" },
    { id: "act_2", kind: "eligibility_checked", message: "Eligibility checked: Expected Credit Loss (ECL) software solution", at: "2026-11-13T10:12:00+06:00" },
    { id: "act_3", kind: "eligibility_checked", message: `Eligibility checked: ${erp?.title ?? "ERP tender"}`, at: "2026-11-12T17:40:00+06:00" },
    { id: "act_4", kind: "tender_saved", message: "Saved tender: Bulk SMS for BPDB online new connection system", at: "2026-11-12T16:00:00+06:00" },
    { id: "act_5", kind: "document_uploaded", message: "Uploaded document: tin_certificate.pdf", at: "2026-11-03T15:12:00+06:00" },
  ];

  const adminActivities: Activity[] = [
    { id: "aact_1", kind: "pdf_uploaded", message: "Tender PDF uploaded for tender 1367106 (extraction running)", at: "2026-11-14T09:05:00+06:00" },
    { id: "aact_2", kind: "requirement_set_completed", message: "Requirement set marked complete for tender 1366673", at: "2026-11-12T15:30:00+06:00" },
    { id: "aact_3", kind: "requirements_reviewed", message: "Reviewed 5 requirements for tender 1369193", at: "2026-11-12T14:55:00+06:00" },
    { id: "aact_4", kind: "user_status_changed", message: "Deactivated admin@test-systems.test", at: "2026-11-10T11:00:00+06:00" },
    { id: "aact_5", kind: "dataset_imported", message: "Imported e-GP dataset sample (460 tenders, demo)", at: "2026-11-09T21:00:00+06:00" },
  ];

  return {
    version: DEMO_VERSION,
    tenders,
    documents,
    requirements,
    companies,
    accounts,
    files,
    matches: {},
    tracked: { co_demo: trackedSeed },
    companyActivities: { co_demo: companyActivities },
    adminActivities,
    sessionUserId: null,
  };
}

export function pickTender(t: Tender): TrackedTender["tender"] {
  return {
    id: t.id,
    egpTenderId: t.egpTenderId,
    title: t.title,
    organization: t.organization,
    closingAt: t.closingAt,
    status: t.status,
    domains: t.domains,
  };
}

export function companyUserRows(state: DemoState): CompanyUserRow[] {
  return state.accounts
    .filter((a) => a.role === "company_user")
    .map((a) => {
      const c = state.companies.find((x) => x.id === a.companyId);
      return {
        userId: a.userId,
        email: a.email,
        isActive: a.isActive,
        createdAt: a.createdAt,
        companyId: a.companyId ?? "",
        companyName: c?.legalName ?? "—",
        profileStatus: c?.profileStatus ?? "incomplete",
      };
    });
}
