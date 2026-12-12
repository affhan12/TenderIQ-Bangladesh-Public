import type { NewTenders, Recommendation } from "./engagement";
import type { DeadlineAlert, TrackingStatus } from "./tracking";
import type { Activity } from "./common";
import type { MatchLabel } from "./match";
import type { Domain, RequirementSetStatus, Tender } from "./tender";

export interface CompanyDashboard {
  relevantOpenTenders: number;
  matchedTenders: number;
  savedTenders: number;
  trackedApplications: number;
  matchOverview: Record<MatchLabel, number>;
  recentOpportunities: Tender[];
  recentActivities: Activity[];
  profileCompletion: { percent: number; missing: string[] };
  /** Saved / in-preparation tenders closing within 72 hours. */
  deadlineAlerts?: DeadlineAlert[];
  recommendations?: Recommendation[];
  newTenders?: NewTenders | null;
  /** Open tenders in the company's domains closing per week (next 8 weeks). */
  closingByWeek?: { weekStart: string; count: number }[];
  /** Tracked tenders per tracking status. */
  trackingByStatus?: { name: TrackingStatus; count: number }[];
  /** Open tenders per business domain of the company. */
  openByDomain?: { domain: Domain; count: number }[];
}

export interface AdminDashboard {
  totalTenders: number;
  openTenders: number;
  closedTenders: number;
  totalCompanyUsers: number;
  activeCompanyUsers: number;
  pendingRequirementReviews: number;
  byDomain: { domain: Domain; count: number }[];
  recentActivities: Activity[];
  /** Tenders published per day (Dhaka time), last 30 days. */
  publishedByDay?: { day: string; count: number }[];
  byRequirementStatus?: Record<RequirementSetStatus, number>;
  /** Company accounts by document verification state. */
  companyVerification?: { name: string; count: number }[];
}

export interface TenderStatistics {
  byDomain: { domain: Domain; open: number; closed: number }[];
  byRequirementStatus: Record<RequirementSetStatus, number>;
  byProcurementMethod: { method: string; count: number }[];
  closingByWeek: { weekStart: string; count: number }[];
  matchingScope: { inScopeOpen: number; withReviewedRequirements: number };
  totals?: {
    total: number;
    open: number;
    closed: number;
    publishedLast7Days: number;
    closingNext7Days: number;
    unclassified: number;
    scraped: number;
    imported: number;
  } | null;
  /** Tenders published per day (Dhaka time), last 30 days. */
  publishedByDay?: { day: string; count: number }[];
  /** Where each tender's domain comes from (admin, collection label, keyword rule, none). */
  labelSources?: { name: string; count: number }[];
  topOrganizations?: { name: string; count: number }[];
  byTenderType?: { name: string; count: number }[];
  byPortalStatus?: { name: string; count: number }[];
}
