import type { LucideIcon } from "lucide-react";
import {
  BadgeCheck,
  ChartColumn,
  Columns3,
  ScanSearch,
  Bookmark,
  Building2,
  ClipboardCheck,
  Database,
  FileStack,
  FileUp,
  FolderOpen,
  LayoutDashboard,
  ListChecks,
  Trophy,
  Search,
  Settings,
  Users,
} from "lucide-react";
import { paths } from "@/routes/paths";
import type { UserRole } from "@/types/auth";

export interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
  end?: boolean;
}

export interface NavGroup {
  title: string;
  items: NavItem[];
}

export const NAVIGATION: Record<UserRole, NavGroup[]> = {
  company_user: [
    {
      title: "Overview",
      items: [{ label: "Dashboard", to: paths.company.dashboard, icon: LayoutDashboard, end: true }],
    },
    {
      title: "Tenders",
      items: [
        { label: "Tender Discovery", to: paths.company.tenders, icon: Search },
        { label: "Eligibility & Matches", to: paths.company.eligibility, icon: ListChecks },
        { label: "Saved & Tracked", to: paths.company.tracked, icon: Bookmark },
        { label: "Compare", to: paths.company.compare, icon: Columns3 },
        { label: "Market Insights", to: paths.company.market, icon: Trophy },
      ],
    },
    {
      title: "Company",
      items: [
        { label: "Company Profile", to: paths.company.profile, icon: Building2 },
        { label: "Documents", to: paths.company.documents, icon: FolderOpen },
        { label: "Settings", to: paths.company.settings, icon: Settings },
      ],
    },
  ],
  admin: [
    {
      title: "Overview",
      items: [
        { label: "Dashboard", to: paths.admin.dashboard, icon: LayoutDashboard, end: true },
        { label: "Tender Statistics", to: paths.admin.statistics, icon: ChartColumn },
        { label: "Market Insights", to: paths.admin.market, icon: Trophy },
      ],
    },
    {
      title: "Tender data",
      items: [
        { label: "Tender Management", to: paths.admin.tenders, icon: FileStack },
        { label: "e-GP Dataset Import", to: paths.admin.import, icon: Database },
        { label: "Tender PDF Upload", to: paths.admin.pdfUpload, icon: FileUp },
        { label: "Requirement Review", to: paths.admin.reviews, icon: ClipboardCheck },
        { label: "Label Accuracy Check", to: paths.admin.labelCheck, icon: ScanSearch },
      ],
    },
    {
      title: "Administration",
      items: [
        { label: "Company Verification", to: paths.admin.verification, icon: BadgeCheck },
        { label: "Company Users", to: paths.admin.users, icon: Users },
        { label: "Settings", to: paths.admin.settings, icon: Settings },
      ],
    },
  ],
};
