/**
 * Service contracts shared by the demo implementation (src/mocks) and the
 * FastAPI implementation (src/services/api). UI code depends only on these.
 */
import type { LabelAuditItem, LabelAuditSource, LabelAuditSummary } from "@/types/engagement";
import type { CsvImportPreview, CsvImportResult, CompanyUserRow } from "@/types/admin";
import type { Award, AwardOverview, CompanyAwardProfile, MarketInsights, TenderAwardInsights, WinnerCount } from "@/types/award";
import type { ChatHistoryItem, ChatReply, ChatSuggestions } from "@/types/chat";
import type { ChangePasswordRequest, LoginRequest, RegisterRequest, User, UserRole } from "@/types/auth";
import type { Activity, Paginated } from "@/types/common";
import type { Company, CompanyCredential, CompanyDetailsUpdate, CompanyFile, CompanyFinancial, CompanyProject, CompanyVerificationRow, FilePurpose, VerificationStatus } from "@/types/company";
import type { AdminDashboard, CompanyDashboard, TenderStatistics } from "@/types/dashboard";
import type { EligibilityAvailability, MatchResult, ReviewRequestRow, SelfReview, SelfReviewDecision } from "@/types/match";
import type { Requirement, RequirementUpdate, TenderDocument } from "@/types/requirement";
import type { Domain, Tender, TenderFacets, TenderQuery } from "@/types/tender";
import type { BidChecklist, TrackedTender, TrackingStatus } from "@/types/tracking";

export interface AuthService {
  login(req: LoginRequest, expectedRole: UserRole): Promise<User>;
  register(req: RegisterRequest): Promise<User>;
  logout(): Promise<void>;
  me(): Promise<User | null>;
  changePassword(req: ChangePasswordRequest): Promise<void>;
  verifyEmail(code: string): Promise<User>;
  /** Returns the server's message ("A new code was sent to …"). */
  resendVerification(): Promise<string>;
  forgotPassword(email: string): Promise<string>;
  resetPassword(email: string, code: string, newPassword: string): Promise<string>;
}

export interface TenderService {
  list(query: TenderQuery): Promise<Paginated<Tender>>;
  get(id: string): Promise<Tender>;
  facets(): Promise<TenderFacets>;
}

export interface MatchService {
  availability(tenderId: string): Promise<EligibilityAvailability>;
  checkEligibility(tenderId: string): Promise<MatchResult>;
  listResults(): Promise<MatchResult[]>;
  getResult(tenderId: string): Promise<MatchResult | null>;
  getSelfReview(tenderId: string): Promise<SelfReview>;
  saveSelfReview(tenderId: string, items: SelfReviewDecision[]): Promise<SelfReview>;
  uploadTenderPdf(tenderId: string, file: File): Promise<TenderDocument>;
  requestReview(tenderId: string): Promise<SelfReview>;
}

export interface TrackingService {
  list(): Promise<TrackedTender[]>;
  save(tenderId: string): Promise<TrackedTender>;
  updateStatus(id: string, status: TrackingStatus): Promise<TrackedTender>;
  remove(id: string): Promise<void>;
  getChecklist(tenderId: string): Promise<BidChecklist>;
  updateChecklist(tenderId: string, done: string[]): Promise<BidChecklist>;
}

export interface CompanyService {
  getProfile(): Promise<Company>;
  updateDetails(update: CompanyDetailsUpdate): Promise<Company>;
  addProject(p: Omit<CompanyProject, "id">): Promise<Company>;
  removeProject(id: string): Promise<Company>;
  addFinancial(f: Omit<CompanyFinancial, "id" | "dataStatus">): Promise<Company>;
  removeFinancial(id: string): Promise<Company>;
  addCredential(c: Omit<CompanyCredential, "id" | "proofStatus">): Promise<Company>;
  removeCredential(id: string): Promise<Company>;
  listFiles(): Promise<CompanyFile[]>;
  uploadFile(file: File, purpose: FilePurpose): Promise<CompanyFile>;
  deleteFile(id: string): Promise<void>;
  dashboard(): Promise<CompanyDashboard>;
  markNewTendersSeen(): Promise<void>;
  getEmailNotifications(): Promise<boolean>;
  setEmailNotifications(enabled: boolean): Promise<boolean>;
}

export interface AdminService {
  dashboard(): Promise<AdminDashboard>;
  statistics(): Promise<TenderStatistics>;
  activities(): Promise<Activity[]>;
  updateTenderDomain(tenderId: string, domain: Domain): Promise<Tender>;
  importCsv(file: File, preview: CsvImportPreview): Promise<CsvImportResult>;
  listDocuments(tenderId: string): Promise<TenderDocument[]>;
  uploadTenderPdf(tenderId: string, file: File): Promise<TenderDocument>;
  listReviewQueue(): Promise<Tender[]>;
  listRequirements(tenderId: string): Promise<Requirement[]>;
  updateRequirement(id: string, update: RequirementUpdate): Promise<Requirement>;
  completeRequirementSet(tenderId: string): Promise<Tender>;
  listCompanyUsers(): Promise<CompanyUserRow[]>;
  setUserActive(userId: string, isActive: boolean): Promise<CompanyUserRow>;
  labelAuditNext(source: LabelAuditSource, count?: number): Promise<LabelAuditItem[]>;
  labelAuditSubmit(tenderId: string, domains: string[]): Promise<void>;
  labelAuditSummary(): Promise<LabelAuditSummary>;
  reviewRequests(): Promise<ReviewRequestRow[]>;
  companyVerification(status?: VerificationStatus): Promise<CompanyVerificationRow[]>;
  reviewCompanyDocument(docId: string, decision: "approved" | "rejected", note?: string): Promise<CompanyVerificationRow>;
  /** Opens the document in a new browser tab. */
  openCompanyDocument(docId: string): Promise<void>;
}

/** Past e-GP contract awards: who won similar work, at what value. */
export interface AwardService {
  tenderInsights(tenderId: string): Promise<TenderAwardInsights>;
  /** Without domains: the company's business domains (company users) or every domain with awards. */
  market(domains?: string[]): Promise<MarketInsights>;
  /** A winning company's awards, by its normalised name (winnerKey). */
  company(winnerKey: string): Promise<CompanyAwardProfile>;
  /** Market Insights page overview: one domain, or every award without a domain. */
  overview(domain?: string): Promise<AwardOverview>;
  /** Awards, most recent first; q searches title, company, procuring entity or tender ID. */
  list(query: { q?: string; domain?: string; page: number; pageSize: number }): Promise<Paginated<Award>>;
  /** Winning companies ranked by contracts won. */
  winners(q?: string, domain?: string, limit?: number): Promise<WinnerCount[]>;
}

export interface ChatService {
  send(message: string): Promise<ChatReply>;
  suggestions(): Promise<ChatSuggestions>;
  history(limit?: number): Promise<ChatHistoryItem[]>;
}
