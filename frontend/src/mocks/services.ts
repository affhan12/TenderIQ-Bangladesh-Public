/**
 * DEMO implementations of the service contracts (VITE_USE_MOCK_API=true).
 * They read and write the browser-only demo store. No request leaves the browser,
 * and the UI labels every result produced here as demo data.
 */
import { parseCsv } from "@/lib/csv";
import { daysUntil } from "@/lib/format";
import { uid } from "@/lib/utils";
import type { AdminService, AuthService, AwardService, ChatService, CompanyService, MatchService, TenderService, TrackingService } from "@/services/contracts";
import type { AwardDataInfo } from "@/types/award";
import type { ChatReply } from "@/types/chat";
import { REQUIRED_CSV_COLUMNS } from "@/types/admin";
import type { User } from "@/types/auth";
import type { Activity } from "@/types/common";
import type { Company, CompanyFile, CredentialType } from "@/types/company";
import type { CompanyDashboard } from "@/types/dashboard";
import type { MatchLabel, MatchResult } from "@/types/match";
import type { BidChecklist, ChecklistItem } from "@/types/tracking";
import type { Tender, TenderQuery, TenderSort } from "@/types/tender";
import { DOMAINS, MATCHING_DOMAINS } from "@/types/tender";
import { runDemoMatching } from "./matching";
import { companyUserRows, pickTender, type DemoAccount } from "./seed";
import { db, demoHash, DemoError, latency, persist } from "./store";

/* ------------------------------------------------------------------ helpers */

function toUser(a: DemoAccount): User {
  return { id: a.userId, email: a.email, role: a.role, companyId: a.companyId, isActive: a.isActive, createdAt: a.createdAt };
}

function currentAccount(): DemoAccount {
  const s = db();
  const a = s.accounts.find((x) => x.userId === s.sessionUserId);
  if (!a || !a.isActive) throw new DemoError("Your session has ended. Please sign in again.", 401);
  return a;
}

function currentCompany(): Company {
  const a = currentAccount();
  const c = db().companies.find((x) => x.id === a.companyId);
  if (!c) throw new DemoError("No company is linked to this account.", 403);
  return c;
}

function requireAdmin(): void {
  if (currentAccount().role !== "admin") throw new DemoError("Administrator access required.", 403);
}

function findTender(id: string): Tender {
  const t = db().tenders.find((x) => x.id === id);
  if (!t) throw new DemoError("Tender not found.", 404);
  return t;
}

function logCompany(companyId: string, kind: Activity["kind"], message: string) {
  const s = db();
  const list = (s.companyActivities[companyId] ??= []);
  list.unshift({ id: uid("act"), kind, message, at: new Date().toISOString() });
  s.companyActivities[companyId] = list.slice(0, 50);
}

function logAdmin(kind: Activity["kind"], message: string) {
  const s = db();
  s.adminActivities.unshift({ id: uid("aact"), kind, message, at: new Date().toISOString() });
  s.adminActivities = s.adminActivities.slice(0, 50);
}

function primaryDomain(t: Tender) {
  return (t.domains.find((d) => d.source === "admin") ?? t.domains.find((d) => d.source === "portal") ?? t.domains[0])?.domain;
}

function profileGaps(c: Company): string[] {
  const gaps: string[] = [];
  if (!c.legalName.trim()) gaps.push("Legal name");
  if (!c.companyType) gaps.push("Company type");
  if (!c.district) gaps.push("District");
  if (!c.yearEstablished) gaps.push("Year established");
  if (c.domains.length === 0) gaps.push("Business domains");
  if (c.projects.length === 0) gaps.push("Past projects");
  if (c.financials.length === 0) gaps.push("Financial information");
  if (c.credentials.length === 0) gaps.push("Licences and certifications");
  return gaps;
}

function touchProfile(c: Company) {
  c.profileStatus = profileGaps(c).length === 0 ? "complete" : "incomplete";
}

function short(title: string, n = 70) {
  return title.length > n ? `${title.slice(0, n)}…` : title;
}

let seededMatches = false;
function ensureSeedMatches() {
  if (seededMatches) return;
  seededMatches = true;
  const s = db();
  if (s.matches.co_demo) return;
  const company = s.companies.find((c) => c.id === "co_demo");
  if (!company) return;
  s.matches.co_demo = ["t_1367183", "t_1366673"]
    .map((id) => s.tenders.find((t) => t.id === id))
    .filter((t): t is Tender => Boolean(t))
    .map((t) => buildResult(t, company, "2026-11-13T10:12:00+06:00"));
  persist();
}

function buildResult(t: Tender, company: Company, at = new Date().toISOString()): MatchResult {
  const s = db();
  const reqs = s.requirements.filter((r) => r.tenderId === t.id);
  const { label, checks } = runDemoMatching(reqs, company, s.files[company.id] ?? []);
  return { id: uid("mr"), tenderId: t.id, tender: pickTender(t), label, computedAt: at, checks };
}

/* ---------------------------------------------------------------- services */

export const mockAuthService: AuthService = {
  async login({ email, password }, expectedRole) {
    await latency(400);
    const s = db();
    const a = s.accounts.find((x) => x.email.toLowerCase() === email.trim().toLowerCase());
    if (!a || a.passwordHash !== demoHash(password)) throw new DemoError("Incorrect email or password.", 401);
    if (a.role !== expectedRole)
      throw new DemoError(expectedRole === "admin" ? "This account is not an administrator account." : "Administrators sign in from the admin login page.", 403);
    if (!a.isActive) throw new DemoError("This account has been deactivated. Contact the TenderIQ administrator.", 403);
    s.sessionUserId = a.userId;
    persist();
    return toUser(a);
  },

  async register(req) {
    await latency(500);
    const s = db();
    if (s.accounts.some((x) => x.email.toLowerCase() === req.email.trim().toLowerCase()))
      throw new DemoError("An account with this email already exists.", 409);
    const companyId = uid("co");
    const company: Company = {
      id: companyId,
      legalName: req.legalName.trim(),
      companyType: req.companyType,
      district: req.district,
      yearEstablished: null,
      profileStatus: "incomplete",
      domains: [],
      projects: [],
      financials: [],
      credentials: [],
    };
    const account: DemoAccount = {
      userId: uid("u"),
      email: req.email.trim(),
      passwordHash: demoHash(req.password),
      role: "company_user",
      companyId,
      isActive: true,
      createdAt: new Date().toISOString(),
    };
    s.companies.push(company);
    s.accounts.push(account);
    s.sessionUserId = account.userId;
    persist();
    return toUser(account);
  },

  async logout() {
    await latency(150);
    db().sessionUserId = null;
    persist();
  },

  async me() {
    await latency(120);
    const s = db();
    const a = s.accounts.find((x) => x.userId === s.sessionUserId);
    return a && a.isActive ? toUser(a) : null;
  },

  async changePassword({ currentPassword, newPassword }) {
    await latency(400);
    const a = currentAccount();
    if (a.passwordHash !== demoHash(currentPassword)) throw new DemoError("Current password is incorrect.", 400);
    a.passwordHash = demoHash(newPassword);
    persist();
  },

  async verifyEmail() {
    await latency(200);
    const u = await mockAuthService.me();
    if (!u) throw new DemoError("Not signed in.", 401);
    return u;
  },

  async resendVerification() {
    throw new DemoError("E-mail codes need the backend (not available in demo mode).", 400);
  },

  async forgotPassword() {
    throw new DemoError("Password reset by e-mail needs the backend. Demo accounts are listed on the sign-in page.", 400);
  },

  async resetPassword() {
    throw new DemoError("Password reset by e-mail needs the backend (not available in demo mode).", 400);
  },
};

const SORTERS: Record<TenderSort, (a: Tender, b: Tender) => number> = {
  closing_soon: (a, b) => (a.status === "open" ? 0 : 1) - (b.status === "open" ? 0 : 1) || (a.status === "open" ? a.closingAt.localeCompare(b.closingAt) : b.closingAt.localeCompare(a.closingAt)),
  closing_asc: (a, b) => a.closingAt.localeCompare(b.closingAt),
  closing_desc: (a, b) => b.closingAt.localeCompare(a.closingAt),
  published_desc: (a, b) => b.publishedAt.localeCompare(a.publishedAt),
  title_asc: (a, b) => a.title.localeCompare(b.title),
};

export const mockTenderService: TenderService = {
  async list(q: TenderQuery) {
    await latency();
    const text = q.q?.trim().toLowerCase() ?? "";
    let items = db().tenders.filter((t) => {
      if (text && !`${t.title} ${t.organization} ${t.egpTenderId}`.toLowerCase().includes(text)) return false;
      if (q.domain && primaryDomain(t) !== q.domain) return false;
      if (q.procurementMethod && t.procurementMethod !== q.procurementMethod) return false;
      if (q.organization && t.organization !== q.organization) return false;
      if (q.status && t.status !== q.status) return false;
      if (q.closingFrom && t.closingAt.slice(0, 10) < q.closingFrom) return false;
      if (q.closingTo && t.closingAt.slice(0, 10) > q.closingTo) return false;
      return true;
    });
    items = [...items].sort(SORTERS[q.sort ?? "closing_asc"]);
    const page = Math.max(1, q.page ?? 1);
    const pageSize = q.pageSize ?? 12;
    return { items: items.slice((page - 1) * pageSize, page * pageSize), total: items.length, page, pageSize };
  },

  async get(id) {
    await latency(200);
    return structuredClone(findTender(id));
  },

  async facets() {
    await latency(80);
    const ts = db().tenders;
    return {
      procurementMethods: [...new Set(ts.map((t) => t.procurementMethod))].sort(),
      organizations: [...new Set(ts.map((t) => t.organization))].sort(),
    };
  },
};

export const mockMatchService: MatchService = {
  async availability(tenderId) {
    await latency(120);
    const t = findTender(tenderId);
    const domain = primaryDomain(t);
    if (!domain || !MATCHING_DOMAINS.includes(domain))
      return { available: false, reason: "out_of_scope_domain", message: "This tender has no domain yet. An administrator sets one in Tender Management before eligibility can be checked." };
    if (t.status === "closed") return { available: false, reason: "tender_closed", message: "This tender has closed." };
    if (t.requirementSetStatus !== "complete")
      return { available: false, reason: "requirements_not_reviewed", message: "The administrator has not finished reviewing this tender's requirements yet." };
    return { available: true };
  },

  async checkEligibility(tenderId) {
    const availability = await this.availability(tenderId);
    if (!availability.available) throw new DemoError(availability.message ?? "Eligibility check is not available.", 409);
    await latency(700);
    ensureSeedMatches();
    const s = db();
    const company = currentCompany();
    const t = findTender(tenderId);
    const result = buildResult(t, company);
    const list = (s.matches[company.id] ??= []).filter((m) => m.tenderId !== tenderId);
    s.matches[company.id] = [result, ...list];
    logCompany(company.id, "eligibility_checked", `Eligibility checked: ${short(t.title)}`);
    persist();
    return result;
  },

  async listResults() {
    await latency();
    ensureSeedMatches();
    return structuredClone(db().matches[currentCompany().id] ?? []);
  },

  async getResult(tenderId) {
    await latency(180);
    ensureSeedMatches();
    const r = (db().matches[currentCompany().id] ?? []).find((m) => m.tenderId === tenderId);
    return r ? structuredClone(r) : null;
  },

  async getSelfReview(tenderId) {
    await latency(120);
    return { tenderId, documentStatus: null, documentError: null, adminComplete: false, requested: demoRequests.has(tenderId), items: [], ready: false };
  },

  async saveSelfReview() {
    throw new DemoError("Reviewing requirements yourself needs the backend (not available in demo mode).", 400);
  },

  async uploadTenderPdf() {
    throw new DemoError("Uploading a tender PDF needs the backend (PDF reading is not available in demo mode).", 400);
  },

  async requestReview(tenderId) {
    await latency(150);
    demoRequests.add(tenderId);
    return { tenderId, documentStatus: null, documentError: null, adminComplete: false, requested: true, items: [], ready: false };
  },
};

const demoRequests = new Set<string>();

export const mockTrackingService: TrackingService = {
  async list() {
    await latency();
    return structuredClone(db().tracked[currentCompany().id] ?? []);
  },

  async save(tenderId) {
    await latency(250);
    const s = db();
    const c = currentCompany();
    const list = (s.tracked[c.id] ??= []);
    const existing = list.find((x) => x.tenderId === tenderId);
    if (existing) return structuredClone(existing);
    const t = findTender(tenderId);
    const item = { id: uid("trk"), tenderId, tender: pickTender(t), status: "saved" as const, updatedAt: new Date().toISOString() };
    list.unshift(item);
    logCompany(c.id, "tender_saved", `Saved tender: ${short(t.title)}`);
    persist();
    return structuredClone(item);
  },

  async updateStatus(id, status) {
    await latency(220);
    const c = currentCompany();
    const item = (db().tracked[c.id] ?? []).find((x) => x.id === id);
    if (!item) throw new DemoError("Tracked tender not found.", 404);
    item.status = status;
    item.updatedAt = new Date().toISOString();
    logCompany(c.id, "tracking_updated", `Tracking status changed to "${status}" for ${short(item.tender.title, 60)}`);
    persist();
    return structuredClone(item);
  },

  async remove(id) {
    await latency(200);
    const s = db();
    const c = currentCompany();
    s.tracked[c.id] = (s.tracked[c.id] ?? []).filter((x) => x.id !== id);
    persist();
  },

  async getChecklist(tenderId) {
    await latency(150);
    return demoChecklist(tenderId);
  },

  async updateChecklist(tenderId, done) {
    await latency(200);
    const s = db();
    const c = currentCompany();
    const keys = MANUAL_STEPS.map((m) => m.key).filter((k) => done.includes(k));
    ((s.checklists ??= {})[c.id] ??= {})[tenderId] = keys;
    let item = (s.tracked[c.id] ?? []).find((x) => x.tenderId === tenderId);
    if (!item && keys.length) item = await mockTrackingService.save(tenderId).then(() => (db().tracked[c.id] ?? []).find((x) => x.tenderId === tenderId));
    if (item && (item.status === "saved" || item.status === "preparing") && keys.length) {
      item.status = keys.includes("offer_submitted") ? "submitted" : "preparing";
      item.updatedAt = new Date().toISOString();
    }
    persist();
    return demoChecklist(tenderId);
  },
};

const MANUAL_STEPS = [
  { key: "egp_registered", label: "Company registered as a tenderer on e-GP", hint: "One-time registration at eprocure.gov.bd; needs the trade licence, TIN and bank details." },
  { key: "document_read", label: "Full tender document read on e-GP", hint: "Check the qualification criteria, the deadline and any pre-bid meeting." },
  { key: "document_fee_paid", label: "Tender document fee paid (if the notice asks for one)", hint: "Paid through an e-GP member bank." },
  { key: "security_ready", label: "Tender security arranged", hint: "Bank guarantee or pay order for the amount in the notice, valid for the period it states." },
  { key: "offer_submitted", label: "Offer prepared and submitted on e-GP", hint: "Submit before the closing time; ticking this marks the tender as submitted." },
];

function demoChecklist(tenderId: string): BidChecklist {
  const s = db();
  const c = currentCompany();
  const t = findTender(tenderId);
  const ticked = s.checklists?.[c.id]?.[tenderId] ?? [];
  const item = (s.tracked[c.id] ?? []).find((x) => x.tenderId === tenderId) ?? null;
  const gaps = profileGaps(c);
  const result = (s.matches[c.id] ?? []).find((m) => m.tenderId === tenderId);
  const items: ChecklistItem[] = [
    { key: "profile", label: "Company profile complete", done: gaps.length === 0, auto: true, detail: gaps.length ? `Missing: ${gaps.join(", ")}` : null, fix: "profile" },
    { key: "documents", label: "Required document copies uploaded (Trade licence, TIN / tax certificate, VAT registration)", done: false, auto: true, detail: "Demo mode does not check uploaded files.", fix: "documents" },
    { key: "eligibility", label: "Eligibility checked", done: Boolean(result), auto: true, detail: result ? `Latest result: ${result.label}` : null, fix: "eligibility" },
    ...MANUAL_STEPS.map((m) => ({ ...m, done: ticked.includes(m.key), auto: false })),
  ];
  return {
    tender: pickTender(t),
    hoursLeft: Math.floor((new Date(t.closingAt).getTime() - Date.now()) / 3_600_000),
    trackingId: item?.id ?? null,
    trackingStatus: item?.status ?? null,
    items,
    done: items.filter((i) => i.done).length,
    total: items.length,
  };
}

const CREDENTIAL_FOR_PURPOSE: Partial<Record<CompanyFile["filePurpose"], CredentialType>> = {
  trade_licence: "trade_licence",
  tax_certificate: "tax_certificate",
  vat_registration: "vat_registration",
  certification: "certification",
};

function mutateCompany(fn: (c: Company) => void, activity?: string): Company {
  const c = currentCompany();
  fn(c);
  touchProfile(c);
  if (activity) logCompany(c.id, "profile_updated", activity);
  persist();
  return structuredClone(c);
}

export const mockCompanyService: CompanyService = {
  async getProfile() {
    await latency();
    return structuredClone(currentCompany());
  },
  async updateDetails(u) {
    await latency(350);
    return mutateCompany((c) => Object.assign(c, u), "Company details updated");
  },
  async addProject(p) {
    await latency(250);
    return mutateCompany((c) => c.projects.push({ ...p, id: uid("prj") }), `Added past project: ${short(p.title, 50)}`);
  },
  async removeProject(id) {
    await latency(200);
    return mutateCompany((c) => (c.projects = c.projects.filter((x) => x.id !== id)), "Removed a past project");
  },
  async addFinancial(f) {
    await latency(250);
    return mutateCompany((c) => {
      if (c.financials.some((x) => x.fiscalYear === f.fiscalYear)) throw new DemoError(`Fiscal year ${f.fiscalYear} already exists.`, 409);
      c.financials.push({ ...f, id: uid("fin"), dataStatus: "self_reported" });
    }, `Added financial information for FY ${f.fiscalYear}`);
  },
  async removeFinancial(id) {
    await latency(200);
    return mutateCompany((c) => (c.financials = c.financials.filter((x) => x.id !== id)), "Removed a financial year");
  },
  async addCredential(cr) {
    await latency(250);
    return mutateCompany((c) => {
      const proof = (db().files[c.id] ?? []).some((f) => CREDENTIAL_FOR_PURPOSE[f.filePurpose] === cr.credentialType);
      c.credentials.push({ ...cr, id: uid("cr"), proofStatus: proof ? "uploaded" : "self_reported" });
    }, `Added credential: ${cr.name}`);
  },
  async removeCredential(id) {
    await latency(200);
    return mutateCompany((c) => (c.credentials = c.credentials.filter((x) => x.id !== id)), "Removed a credential");
  },

  async listFiles() {
    await latency();
    return structuredClone(db().files[currentCompany().id] ?? []);
  },
  async uploadFile(file, purpose) {
    await latency(600);
    const s = db();
    const c = currentCompany();
    const record: CompanyFile = { id: uid("file"), filePurpose: purpose, fileName: file.name, sizeBytes: file.size, uploadedAt: new Date().toISOString() };
    (s.files[c.id] ??= []).unshift(record);
    const credType = CREDENTIAL_FOR_PURPOSE[purpose];
    if (credType) c.credentials.filter((x) => x.credentialType === credType).forEach((x) => (x.proofStatus = "uploaded"));
    logCompany(c.id, "document_uploaded", `Uploaded document: ${file.name}`);
    persist();
    return structuredClone(record);
  },
  async deleteFile(id) {
    await latency(250);
    const s = db();
    const c = currentCompany();
    const removed = (s.files[c.id] ?? []).find((f) => f.id === id);
    s.files[c.id] = (s.files[c.id] ?? []).filter((f) => f.id !== id);
    if (removed) {
      const credType = CREDENTIAL_FOR_PURPOSE[removed.filePurpose];
      const stillHas = s.files[c.id].some((f) => f.filePurpose === removed.filePurpose);
      if (credType && !stillHas) c.credentials.filter((x) => x.credentialType === credType).forEach((x) => (x.proofStatus = "self_reported"));
      logCompany(c.id, "document_deleted", `Deleted document: ${removed.fileName}`);
    }
    persist();
  },

  async dashboard(): Promise<CompanyDashboard> {
    await latency(350);
    ensureSeedMatches();
    const s = db();
    const c = currentCompany();
    const inDomains = s.tenders.filter((t) => t.status === "open" && c.domains.includes(primaryDomain(t)!));
    const matches = s.matches[c.id] ?? [];
    const tracked = s.tracked[c.id] ?? [];
    const overview: Record<MatchLabel, number> = { relevant: 0, possibly_relevant: 0, not_eligible: 0 };
    matches.forEach((m) => overview[m.label]++);
    const gaps = profileGaps(c);
    return {
      relevantOpenTenders: inDomains.length,
      matchedTenders: overview.relevant + overview.possibly_relevant,
      savedTenders: tracked.filter((t) => t.status === "saved").length,
      trackedApplications: tracked.filter((t) => t.status !== "saved").length,
      matchOverview: overview,
      recentOpportunities: structuredClone(
        [...inDomains].filter((t) => daysUntil(t.closingAt) >= 0).sort((a, b) => b.publishedAt.localeCompare(a.publishedAt)).slice(0, 6),
      ),
      recentActivities: structuredClone((s.companyActivities[c.id] ?? []).slice(0, 8)),
      profileCompletion: { percent: Math.round(((8 - gaps.length) / 8) * 100), missing: gaps },
      recommendations: inDomains
        .filter((t) => daysUntil(t.closingAt) >= 1 && !tracked.some((x) => x.tenderId === t.id && ["submitted", "won", "lost"].includes(x.status)))
        .map((t) => {
          const m = matches.find((x) => x.tenderId === t.id);
          const reasons = [`In your domain: ${primaryDomain(t)}`];
          let score = 30;
          if (m?.label === "relevant") (score += 40), reasons.push("Your eligibility check passed (preliminary)");
          else if (m?.label === "possibly_relevant") (score += 20), reasons.push("Eligibility check: possibly relevant");
          else if (m?.label === "not_eligible") (score -= 40), reasons.push("Eligibility check failed a mandatory requirement");
          const d = daysUntil(t.closingAt);
          if (d >= 7) (score += 10), reasons.push(`${d} days to prepare`);
          else if (d >= 3) (score += 5), reasons.push(`${d} days to prepare`);
          else (score -= 10), reasons.push("Closes in under 3 days");
          return { tender: structuredClone(t), score, reasons };
        })
        .sort((a, b) => b.score - a.score || a.tender.closingAt.localeCompare(b.tender.closingAt))
        .slice(0, 5),
      newTenders: null,
      deadlineAlerts: [],
    };
  },

  async markNewTendersSeen() {
    await latency(120);
  },

  async getEmailNotifications() {
    await latency(100);
    return demoEmailNotifications;
  },

  async setEmailNotifications(enabled) {
    await latency(150);
    demoEmailNotifications = enabled;
    return enabled;
  },
};

let demoEmailNotifications = true;

export const mockAdminService: AdminService = {
  async dashboard() {
    await latency(350);
    requireAdmin();
    const s = db();
    const users = s.accounts.filter((a) => a.role === "company_user");
    return {
      totalTenders: s.tenders.length,
      openTenders: s.tenders.filter((t) => t.status === "open").length,
      closedTenders: s.tenders.filter((t) => t.status === "closed").length,
      totalCompanyUsers: users.length,
      activeCompanyUsers: users.filter((u) => u.isActive).length,
      pendingRequirementReviews: s.tenders.filter((t) => t.requirementSetStatus === "pending_review").length,
      byDomain: DOMAINS.map((domain) => ({ domain, count: s.tenders.filter((t) => primaryDomain(t) === domain).length })),
      recentActivities: structuredClone(s.adminActivities.slice(0, 8)),
    };
  },

  async statistics() {
    await latency(350);
    requireAdmin();
    const ts = db().tenders;
    const methods = new Map<string, number>();
    ts.forEach((t) => methods.set(t.procurementMethod, (methods.get(t.procurementMethod) ?? 0) + 1));
    const weeks = new Map<string, number>();
    ts.filter((t) => t.status === "open").forEach((t) => {
      const d = new Date(t.closingAt);
      const monday = new Date(d);
      monday.setDate(d.getDate() - ((d.getDay() + 6) % 7));
      const key = monday.toISOString().slice(0, 10);
      weeks.set(key, (weeks.get(key) ?? 0) + 1);
    });
    const inScope = ts.filter((t) => t.status === "open" && MATCHING_DOMAINS.includes(primaryDomain(t)!));
    return {
      byDomain: DOMAINS.map((domain) => ({
        domain,
        open: ts.filter((t) => primaryDomain(t) === domain && t.status === "open").length,
        closed: ts.filter((t) => primaryDomain(t) === domain && t.status === "closed").length,
      })),
      byRequirementStatus: {
        no_document: ts.filter((t) => t.requirementSetStatus === "no_document").length,
        extracting: ts.filter((t) => t.requirementSetStatus === "extracting").length,
        pending_review: ts.filter((t) => t.requirementSetStatus === "pending_review").length,
        complete: ts.filter((t) => t.requirementSetStatus === "complete").length,
      },
      byProcurementMethod: [...methods.entries()].map(([method, count]) => ({ method, count })).sort((a, b) => b.count - a.count),
      closingByWeek: [...weeks.entries()].map(([weekStart, count]) => ({ weekStart, count })).sort((a, b) => a.weekStart.localeCompare(b.weekStart)),
      matchingScope: { inScopeOpen: inScope.length, withReviewedRequirements: inScope.filter((t) => t.requirementSetStatus === "complete").length },
      totals: {
        total: ts.length,
        open: ts.filter((t) => t.status === "open").length,
        closed: ts.filter((t) => t.status === "closed").length,
        publishedLast7Days: ts.filter((t) => Date.now() - new Date(t.publishedAt).getTime() <= 7 * 86_400_000).length,
        closingNext7Days: ts.filter((t) => t.status === "open" && daysUntil(t.closingAt) <= 7).length,
        unclassified: ts.filter((t) => t.domains.length === 0).length,
        scraped: 0,
        imported: ts.length,
      },
      topOrganizations: [...ts.filter((t) => t.status === "open").reduce((m, t) => m.set(t.organization, (m.get(t.organization) ?? 0) + 1), new Map<string, number>())]
        .map(([name, count]) => ({ name, count }))
        .sort((a, b) => b.count - a.count)
        .slice(0, 10),
    };
  },

  async activities() {
    await latency();
    requireAdmin();
    return structuredClone(db().adminActivities);
  },

  async updateTenderDomain(tenderId, domain) {
    await latency(300);
    requireAdmin();
    const t = findTender(tenderId);
    t.domains = [...t.domains.filter((d) => d.source !== "admin"), { domain, source: "admin" }];
    logAdmin("tender_updated", `Domain for tender ${t.egpTenderId} set to ${domain}`);
    persist();
    return structuredClone(t);
  },

  async importCsv(file, preview) {
    await latency(900);
    requireAdmin();
    const s = db();
    const rows = parseCsv(await file.text());
    const header = rows[0]?.map((h) => h.trim()) ?? [];
    const idx = Object.fromEntries(REQUIRED_CSV_COLUMNS.map((c) => [c, header.indexOf(c)]));
    const seen = new Set<string>();
    let updated = 0;
    for (const r of rows.slice(1)) {
      const id = r[idx.tender_id]?.trim();
      if (!id || seen.has(id)) continue;
      seen.add(id);
      if (s.tenders.some((t) => t.egpTenderId === id)) updated++;
    }
    const inserted = preview.validRows - preview.duplicateIdsInFile - updated;
    logAdmin("dataset_imported", `CSV import validated (demo): ${file.name}, ${preview.validRows} valid rows`);
    persist();
    // Demo mode validates and counts only; the tender records themselves are not added.
    return { inserted: Math.max(0, inserted), updated, skipped: preview.totalRows - preview.validRows + preview.duplicateIdsInFile };
  },

  async listDocuments(tenderId) {
    await latency(200);
    requireAdmin();
    return structuredClone(db().documents.filter((d) => d.tenderId === tenderId).sort((a, b) => b.versionNo - a.versionNo));
  },

  async uploadTenderPdf(tenderId, file) {
    await latency(900);
    requireAdmin();
    const s = db();
    const t = findTender(tenderId);
    const versionNo = s.documents.filter((d) => d.tenderId === tenderId).length + 1;
    const doc = { id: uid("doc"), tenderId, versionNo, fileName: file.name, sizeBytes: file.size, status: "extracting" as const, uploadedAt: new Date().toISOString() };
    s.documents.push(doc);
    t.requirementSetStatus = "extracting";
    logAdmin("pdf_uploaded", `Tender PDF uploaded for tender ${t.egpTenderId} (v${versionNo})`);
    persist();
    return structuredClone(doc);
  },

  async listReviewQueue() {
    await latency();
    requireAdmin();
    return structuredClone(
      db().tenders.filter((t) => t.requirementSetStatus === "pending_review" || t.requirementSetStatus === "complete" || t.requirementSetStatus === "extracting"),
    );
  },

  async listRequirements(tenderId) {
    await latency(250);
    requireAdmin();
    return structuredClone(db().requirements.filter((r) => r.tenderId === tenderId));
  },

  async updateRequirement(id, update) {
    await latency(220);
    requireAdmin();
    const s = db();
    const r = s.requirements.find((x) => x.id === id);
    if (!r) throw new DemoError("Requirement not found.", 404);
    Object.assign(r, update);
    const t = findTender(r.tenderId);
    if (t.requirementSetStatus === "complete") t.requirementSetStatus = "pending_review";
    persist();
    return structuredClone(r);
  },

  async completeRequirementSet(tenderId) {
    await latency(300);
    requireAdmin();
    const s = db();
    const t = findTender(tenderId);
    const reqs = s.requirements.filter((r) => r.tenderId === tenderId);
    if (reqs.length === 0) throw new DemoError("There are no requirements to confirm.", 409);
    if (reqs.some((r) => r.reviewStatus === "proposed")) throw new DemoError("Review every proposed requirement before marking the set complete.", 409);
    t.requirementSetStatus = "complete";
    logAdmin("requirement_set_completed", `Requirement set marked complete for tender ${t.egpTenderId}`);
    persist();
    return structuredClone(t);
  },

  async listCompanyUsers() {
    await latency();
    requireAdmin();
    return companyUserRows(db());
  },

  async setUserActive(userId, isActive) {
    await latency(300);
    requireAdmin();
    const s = db();
    const a = s.accounts.find((x) => x.userId === userId && x.role === "company_user");
    if (!a) throw new DemoError("User not found.", 404);
    a.isActive = isActive;
    logAdmin("user_status_changed", `${isActive ? "Activated" : "Deactivated"} ${a.email}`);
    persist();
    return companyUserRows(s).find((r) => r.userId === userId)!;
  },

  async labelAuditNext(_source, count = 10) {
    await latency(200);
    requireAdmin();
    const done = new Set(demoAudits.map((a) => a.tenderId));
    return db()
      .tenders.filter((t) => !done.has(t.id))
      .slice(0, count)
      .map((t) => ({ tenderId: t.id, egpTenderId: t.egpTenderId, title: t.title, organization: t.organization, portalCategory: t.portalCategory }));
  },

  async labelAuditSubmit(tenderId, domains) {
    await latency(150);
    requireAdmin();
    const t = findTender(tenderId);
    demoAudits = [...demoAudits.filter((a) => a.tenderId !== tenderId), { tenderId, domains, system: t.domains.map((d) => d.domain) }];
  },

  async labelAuditSummary() {
    await latency(150);
    requireAdmin();
    const n = demoAudits.length;
    const exact = demoAudits.filter((a) => [...new Set(a.system)].sort().join("|") === [...a.domains].sort().join("|")).length;
    const overlap = demoAudits.filter((a) => a.domains.some((d) => a.system.includes(d)) || (!a.domains.length && !a.system.length)).length;
    const rate = (x: number) => (n ? Math.round((x / n) * 1000) / 1000 : null);
    return {
      audited: n,
      bySource: n ? [{ source: "all", audited: n, exact, overlap, exactRate: rate(exact), overlapRate: rate(overlap) }] : [],
      byDomain: [],
      noneFits: demoAudits.filter((a) => !a.domains.length).length,
      note: "Demo mode: answers are kept in memory only.",
    };
  },

  async companyVerification() {
    await latency(150);
    requireAdmin();
    return [];
  },

  async reviewCompanyDocument() {
    throw new DemoError("Document review needs the backend (files are not stored in demo mode).", 400);
  },

  async openCompanyDocument() {
    throw new DemoError("Files are not stored in demo mode.", 400);
  },

  async reviewRequests() {
    await latency(150);
    requireAdmin();
    return [...demoRequests].map((id) => {
      const t = findTender(id);
      return { tender: pickTender(t), requests: 1, latestRequestAt: new Date().toISOString(), requirementSetStatus: t.requirementSetStatus, hasDocument: false };
    });
  },
};

let demoAudits: { tenderId: string; domains: string[]; system: string[] }[] = [];

/* --------------------------------------------------------------- chat (demo) */

const DEMO_CHAT_SUGGESTIONS = ["Show open software tenders", "Show open construction tenders", "Show open medical equipment tenders"];

/** Demo mode only: the intent model runs on the backend, so here words are just matched against demo tender titles. */
const NO_AWARD_DATA: AwardDataInfo = { totalAwards: 0, firstSigningDate: null, lastSigningDate: null, source: "demo" };

/** Demo mode has no e-GP award data; the UI shows its empty state. */
export const mockAwardService: AwardService = {
  async tenderInsights() {
    await latency(200);
    currentAccount();
    return { ownAwards: [], similarAwards: [], typicalValue: null, frequentWinners: [], methods: [], data: NO_AWARD_DATA, note: "Award data is not available in demo mode." };
  },
  async market() {
    await latency(200);
    currentAccount();
    return { domains: [], data: NO_AWARD_DATA, note: "Award data is not available in demo mode." };
  },
  async company() {
    await latency(200);
    throw new DemoError("Award data is not available in demo mode.");
  },
  async overview() {
    await latency(200);
    currentAccount();
    return { domain: null, contracts: 0, companies: 0, totalValueBdt: 0, typicalValue: null, top5Share: 0, valueBands: [], methods: [], domains: [], topWinners: [], ministries: [], districts: [], data: NO_AWARD_DATA, note: "Award data is not available in demo mode." };
  },
  async list(query) {
    await latency(200);
    return { items: [], total: 0, page: query.page, pageSize: query.pageSize };
  },
  async winners() {
    await latency(200);
    return [];
  },
};

export const mockChatService: ChatService = {
  async send(message): Promise<ChatReply> {
    await latency(400);
    currentAccount();
    const bangla = /[\u0980-\u09FF]/.test(message);
    const words = message.toLowerCase().split(/\s+/).filter((w) => w.length > 3);
    const hits = db()
      .tenders.filter((t) => t.status === "open" && words.some((w) => t.title.toLowerCase().includes(w)))
      .slice(0, 5);
    const reply = hits.length
      ? bangla
        ? `ডেমো ডেটা: শিরোনামে মিল আছে এমন ${hits.length}টি খোলা টেন্ডার।`
        : `Demo data: ${hits.length} open tender(s) whose title matches your words.`
      : bangla
        ? "ডেমো মোডে সহকারী শুধু ডেমো টেন্ডারের শিরোনামে শব্দ মেলায়। পুরো উত্তরের জন্য backend চালু করুন।"
        : "In demo mode the assistant only matches words in demo tender titles. Run the backend for full answers.";
    return {
      reply,
      intent: "demo",
      understood: hits.length > 0,
      confidence: null,
      tenders: hits.map((t) => ({ id: t.id, egpTenderId: t.egpTenderId, title: t.title, organization: t.organization, closingAt: t.closingAt, status: t.status, domains: t.domains })),
      suggestions: hits.length ? [] : DEMO_CHAT_SUGGESTIONS,
      link: null,
      at: new Date().toISOString(),
    };
  },
  async suggestions() {
    await latency();
    return { suggestions: DEMO_CHAT_SUGGESTIONS, notice: "Demo data: the chat assistant's intent model runs only on the backend." };
  },
  async history() {
    return [];
  },
};
