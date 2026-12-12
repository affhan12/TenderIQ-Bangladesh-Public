import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { FullPageLoader } from "@/components/layout/FullPageLoader";
import { LoadingRows } from "@/components/common/States";
import { ToastProvider } from "@/components/ui/toast";
import { AuthProvider } from "@/context/AuthContext";
import { GuestRoute, ProtectedRoute, RootRedirect } from "@/routes/ProtectedRoute";

const LoginPage = lazy(() => import("@/pages/auth/LoginPage"));
const RegisterPage = lazy(() => import("@/pages/auth/RegisterPage"));
const AdminLoginPage = lazy(() => import("@/pages/auth/AdminLoginPage"));
const VerifyEmailPage = lazy(() => import("@/pages/auth/VerifyEmailPage"));
const ForgotPasswordPage = lazy(() => import("@/pages/auth/ForgotPasswordPage"));

const CompanyDashboardPage = lazy(() => import("@/pages/company/DashboardPage"));
const TenderDiscoveryPage = lazy(() => import("@/pages/company/TenderDiscoveryPage"));
const TenderDetailsPage = lazy(() => import("@/pages/company/TenderDetailsPage"));
const EligibilityListPage = lazy(() => import("@/pages/company/EligibilityPage").then((m) => ({ default: m.EligibilityListPage })));
const EligibilityResultPage = lazy(() => import("@/pages/company/EligibilityPage").then((m) => ({ default: m.EligibilityResultPage })));
const TrackedTendersPage = lazy(() => import("@/pages/company/TrackedTendersPage"));
const CompanyProfilePage = lazy(() => import("@/pages/company/CompanyProfilePage"));
const CompanyDocumentsPage = lazy(() => import("@/pages/company/CompanyDocumentsPage"));

const AdminDashboardPage = lazy(() => import("@/pages/admin/AdminDashboardPage"));
const TenderManagementPage = lazy(() => import("@/pages/admin/TenderManagementPage"));
const AdminTenderDetailsPage = lazy(() => import("@/pages/admin/AdminTenderDetailsPage"));
const DatasetImportPage = lazy(() => import("@/pages/admin/DatasetImportPage"));
const PdfUploadPage = lazy(() => import("@/pages/admin/PdfUploadPage"));
const RequirementReviewPage = lazy(() => import("@/pages/admin/RequirementReviewPage"));
const UserManagementPage = lazy(() => import("@/pages/admin/UserManagementPage"));
const TenderStatisticsPage = lazy(() => import("@/pages/admin/TenderStatisticsPage"));

const ComparePage = lazy(() => import("@/pages/company/ComparePage"));
const CompanyVerificationPage = lazy(() => import("@/pages/admin/CompanyVerificationPage"));
const LabelCheckPage = lazy(() => import("@/pages/admin/LabelCheckPage"));
const SettingsPage = lazy(() => import("@/pages/shared/SettingsPage"));
const MarketInsightsPage = lazy(() => import("@/pages/shared/MarketInsightsPage"));
const NotFoundPage = lazy(() => import("@/pages/shared/NotFoundPage"));

/** Suspense boundary for pages inside the app shell (keeps the sidebar visible while a page loads). */
function Page({ children }: { children: ReactNode }) {
  return <Suspense fallback={<LoadingRows rows={6} />}>{children}</Suspense>;
}

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Suspense fallback={<FullPageLoader />}>
            <Routes>
              <Route path="/" element={<RootRedirect />} />
              <Route path="/login" element={<GuestRoute><LoginPage /></GuestRoute>} />
              <Route path="/register" element={<GuestRoute><RegisterPage /></GuestRoute>} />
              <Route path="/admin/login" element={<GuestRoute><AdminLoginPage /></GuestRoute>} />
              <Route path="/verify-email" element={<VerifyEmailPage />} />
              <Route path="/forgot-password" element={<GuestRoute><ForgotPasswordPage /></GuestRoute>} />

              <Route path="/app" element={<ProtectedRoute role="company_user"><AppShell role="company_user" /></ProtectedRoute>}>
                <Route index element={<Page><CompanyDashboardPage /></Page>} />
                <Route path="tenders" element={<Page><TenderDiscoveryPage /></Page>} />
                <Route path="tenders/:tenderId" element={<Page><TenderDetailsPage /></Page>} />
                <Route path="eligibility" element={<Page><EligibilityListPage /></Page>} />
                <Route path="eligibility/:tenderId" element={<Page><EligibilityResultPage /></Page>} />
                <Route path="tracked" element={<Page><TrackedTendersPage /></Page>} />
                <Route path="profile" element={<Page><CompanyProfilePage /></Page>} />
                <Route path="documents" element={<Page><CompanyDocumentsPage /></Page>} />
                <Route path="market" element={<Page><MarketInsightsPage /></Page>} />
                <Route path="compare" element={<Page><ComparePage /></Page>} />
                <Route path="settings" element={<Page><SettingsPage /></Page>} />
                <Route path="*" element={<Navigate to="/app" replace />} />
              </Route>

              <Route path="/admin" element={<ProtectedRoute role="admin"><AppShell role="admin" /></ProtectedRoute>}>
                <Route index element={<Page><AdminDashboardPage /></Page>} />
                <Route path="tenders" element={<Page><TenderManagementPage /></Page>} />
                <Route path="tenders/:tenderId" element={<Page><AdminTenderDetailsPage /></Page>} />
                <Route path="import" element={<Page><DatasetImportPage /></Page>} />
                <Route path="pdf-upload" element={<Page><PdfUploadPage /></Page>} />
                <Route path="reviews" element={<Page><RequirementReviewPage /></Page>} />
                <Route path="users" element={<Page><UserManagementPage /></Page>} />
                <Route path="statistics" element={<Page><TenderStatisticsPage /></Page>} />
                <Route path="label-check" element={<Page><LabelCheckPage /></Page>} />
                <Route path="verification" element={<Page><CompanyVerificationPage /></Page>} />
                <Route path="market" element={<Page><MarketInsightsPage /></Page>} />
                <Route path="settings" element={<Page><SettingsPage /></Page>} />
                <Route path="*" element={<Navigate to="/admin" replace />} />
              </Route>

              <Route path="*" element={<NotFoundPage />} />
            </Routes>
          </Suspense>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
