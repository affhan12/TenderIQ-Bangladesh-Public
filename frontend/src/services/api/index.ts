/**
 * FastAPI implementations of the service contracts.
 * Endpoint paths follow the approved architecture; adjust them here only if the backend changes.
 */
import { http } from "@/services/http";
import type { AdminService, AuthService, AwardService, ChatService, CompanyService, MatchService, TenderService, TrackingService } from "@/services/contracts";
import type { Award, AwardOverview, CompanyAwardProfile, MarketInsights, TenderAwardInsights, WinnerCount } from "@/types/award";
import type { ChatHistoryItem, ChatReply, ChatSuggestions } from "@/types/chat";
import type { CsvImportResult, CompanyUserRow } from "@/types/admin";
import type { User } from "@/types/auth";
import type { Activity, Paginated } from "@/types/common";
import type { Company, CompanyFile, CompanyVerificationRow } from "@/types/company";
import type { AdminDashboard, CompanyDashboard, TenderStatistics } from "@/types/dashboard";
import type { EligibilityAvailability, MatchResult, ReviewRequestRow, SelfReview } from "@/types/match";
import type { Requirement, TenderDocument } from "@/types/requirement";
import type { Tender, TenderFacets } from "@/types/tender";
import type { BidChecklist, TrackedTender } from "@/types/tracking";
import type { LabelAuditItem, LabelAuditSummary } from "@/types/engagement";

const data = <T,>(p: Promise<{ data: T }>) => p.then((r) => r.data);

export const apiAuthService: AuthService = {
  async login(req, expectedRole) {
    const user = await data<User>(http.post("/api/auth/login", req));
    if (user.role !== expectedRole) {
      await http.post("/api/auth/logout");
      throw new Error(expectedRole === "admin" ? "This account is not an administrator account." : "Administrators sign in from the admin login page.");
    }
    return user;
  },
  register: (req) => data<User>(http.post("/api/auth/register", req)),
  logout: () => http.post("/api/auth/logout").then(() => undefined),
  async me() {
    try {
      return await data<User>(http.get("/api/auth/me"));
    } catch {
      return null;
    }
  },
  changePassword: (req) => http.post("/api/auth/change-password", req).then(() => undefined),
  verifyEmail: (code) => data<User>(http.post("/api/auth/verify-email", { code })),
  resendVerification: () => data<{ detail: string }>(http.post("/api/auth/resend-verification")).then((r) => r.detail),
  forgotPassword: (email) => data<{ detail: string }>(http.post("/api/auth/forgot-password", { email })).then((r) => r.detail),
  resetPassword: (email, code, newPassword) => data<{ detail: string }>(http.post("/api/auth/reset-password", { email, code, newPassword })).then((r) => r.detail),
};

export const apiTenderService: TenderService = {
  list: (query) => data<Paginated<Tender>>(http.get("/api/tenders", { params: query })),
  get: (id) => data<Tender>(http.get(`/api/tenders/${id}`)),
  facets: () => data<TenderFacets>(http.get("/api/tenders/facets")),
};

export const apiMatchService: MatchService = {
  availability: (tenderId) => data<EligibilityAvailability>(http.get(`/api/tenders/${tenderId}/eligibility/availability`)),
  checkEligibility: (tenderId) => data<MatchResult>(http.post(`/api/tenders/${tenderId}/eligibility`)),
  listResults: () => data<MatchResult[]>(http.get("/api/match-results")),
  async getResult(tenderId) {
    const results = await data<MatchResult[]>(http.get("/api/match-results", { params: { tenderId } }));
    return results[0] ?? null;
  },
  getSelfReview: (tenderId) => data<SelfReview>(http.get(`/api/tenders/${tenderId}/self-review`)),
  saveSelfReview: (tenderId, items) => data<SelfReview>(http.put(`/api/tenders/${tenderId}/self-review`, { items })),
  uploadTenderPdf(tenderId, file) {
    const form = new FormData();
    form.append("file", file);
    return data<TenderDocument>(http.post(`/api/tenders/${tenderId}/tender-pdf`, form));
  },
  requestReview: (tenderId) => data<SelfReview>(http.post(`/api/tenders/${tenderId}/review-request`)),
};

export const apiTrackingService: TrackingService = {
  list: () => data<TrackedTender[]>(http.get("/api/tracked-tenders")),
  save: (tenderId) => data<TrackedTender>(http.post("/api/tracked-tenders", { tenderId })),
  updateStatus: (id, status) => data<TrackedTender>(http.patch(`/api/tracked-tenders/${id}`, { status })),
  remove: (id) => http.delete(`/api/tracked-tenders/${id}`).then(() => undefined),
  getChecklist: (tenderId) => data<BidChecklist>(http.get(`/api/tenders/${tenderId}/bid-checklist`)),
  updateChecklist: (tenderId, done) => data<BidChecklist>(http.put(`/api/tenders/${tenderId}/bid-checklist`, { done })),
};

export const apiCompanyService: CompanyService = {
  getProfile: () => data<Company>(http.get("/api/company/profile")),
  updateDetails: (u) => data<Company>(http.put("/api/company/profile", u)),
  addProject: (p) => data<Company>(http.post("/api/company/projects", p)),
  removeProject: (id) => data<Company>(http.delete(`/api/company/projects/${id}`)),
  addFinancial: (f) => data<Company>(http.post("/api/company/financials", f)),
  removeFinancial: (id) => data<Company>(http.delete(`/api/company/financials/${id}`)),
  addCredential: (c) => data<Company>(http.post("/api/company/credentials", c)),
  removeCredential: (id) => data<Company>(http.delete(`/api/company/credentials/${id}`)),
  listFiles: () => data<CompanyFile[]>(http.get("/api/company/files")),
  uploadFile(file, purpose) {
    const form = new FormData();
    form.append("file", file);
    form.append("file_purpose", purpose);
    return data<CompanyFile>(http.post("/api/company/files", form));
  },
  deleteFile: (id) => http.delete(`/api/company/files/${id}`).then(() => undefined),
  dashboard: () => data<CompanyDashboard>(http.get("/api/dashboard/company")),
  markNewTendersSeen: () => http.post("/api/dashboard/company/new-tenders/seen").then(() => undefined),
  getEmailNotifications: () => data<{ emailNotifications: boolean }>(http.get("/api/company/notifications")).then((r) => r.emailNotifications),
  setEmailNotifications: (enabled) => data<{ emailNotifications: boolean }>(http.put("/api/company/notifications", { emailNotifications: enabled })).then((r) => r.emailNotifications),
};

export const apiAdminService: AdminService = {
  dashboard: () => data<AdminDashboard>(http.get("/api/admin/dashboard")),
  statistics: () => data<TenderStatistics>(http.get("/api/admin/statistics")),
  activities: () => data<Activity[]>(http.get("/api/admin/activities")),
  updateTenderDomain: (tenderId, domain) => data<Tender>(http.patch(`/api/admin/tenders/${tenderId}`, { domain })),
  importCsv(file) {
    const form = new FormData();
    form.append("file", file);
    return data<CsvImportResult>(http.post("/api/admin/imports", form));
  },
  listDocuments: (tenderId) => data<TenderDocument[]>(http.get(`/api/admin/tenders/${tenderId}/documents`)),
  uploadTenderPdf(tenderId, file) {
    const form = new FormData();
    form.append("file", file);
    return data<TenderDocument>(http.post(`/api/admin/tenders/${tenderId}/documents`, form));
  },
  listReviewQueue: () => data<Tender[]>(http.get("/api/admin/requirement-reviews")),
  listRequirements: (tenderId) => data<Requirement[]>(http.get(`/api/admin/tenders/${tenderId}/requirements`)),
  updateRequirement: (id, update) => data<Requirement>(http.patch(`/api/admin/requirements/${id}`, update)),
  completeRequirementSet: (tenderId) => data<Tender>(http.post(`/api/admin/tenders/${tenderId}/requirements/complete`)),
  listCompanyUsers: () => data<CompanyUserRow[]>(http.get("/api/admin/users")),
  setUserActive: (userId, isActive) => data<CompanyUserRow>(http.patch(`/api/admin/users/${userId}`, { isActive })),
  labelAuditNext: (source, count = 10) => data<LabelAuditItem[]>(http.get("/api/admin/label-audit/next", { params: { source, count } })),
  labelAuditSubmit: (tenderId, domains) => http.post("/api/admin/label-audit", { tenderId, domains }).then(() => undefined),
  labelAuditSummary: () => data<LabelAuditSummary>(http.get("/api/admin/label-audit/summary")),
  reviewRequests: () => data<ReviewRequestRow[]>(http.get("/api/admin/review-requests")),
  companyVerification: (status) => data<CompanyVerificationRow[]>(http.get("/api/admin/company-verification", { params: status ? { status } : {} })),
  reviewCompanyDocument: (docId, decision, note) => data<CompanyVerificationRow>(http.post(`/api/admin/company-documents/${docId}/review`, { decision, note: note || null })),
  async openCompanyDocument(docId) {
    const tab = window.open("", "_blank");
    const res = await http.get<Blob>(`/api/admin/company-documents/${docId}/download`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    if (tab) tab.location.href = url;
    else window.location.assign(url);
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },
};

export const apiAwardService: AwardService = {
  tenderInsights: (tenderId) => data<TenderAwardInsights>(http.get(`/api/awards/tenders/${tenderId}`)),
  market(domains) {
    // FastAPI reads a repeated query parameter (?domain=A&domain=B), not Axios's default domain[]=A.
    const params = new URLSearchParams();
    (domains ?? []).forEach((d) => params.append("domain", d));
    return data<MarketInsights>(http.get("/api/awards/market", { params }));
  },
  company: (winnerKey) => data<CompanyAwardProfile>(http.get("/api/awards/companies", { params: { key: winnerKey } })),
  overview: (domain) => data<AwardOverview>(http.get("/api/awards/overview", { params: { domain } })),
  list: (query) => data<Paginated<Award>>(http.get("/api/awards/list", { params: query })),
  winners: (q, domain, limit = 20) => data<WinnerCount[]>(http.get("/api/awards/winners", { params: { q, domain, limit } })),
};

export const apiChatService: ChatService = {
  send: (message) => data<ChatReply>(http.post("/api/chat", { message })),
  suggestions: () => data<ChatSuggestions>(http.get("/api/chat/suggestions")),
  history: (limit = 30) => data<ChatHistoryItem[]>(http.get("/api/chat/history", { params: { limit } })),
};
