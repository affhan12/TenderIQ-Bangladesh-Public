import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { FullPageLoader } from "@/components/layout/FullPageLoader";
import { useAuth } from "@/context/AuthContext";
import type { UserRole } from "@/types/auth";
import { paths } from "./paths";

export function homeFor(role: UserRole) {
  return role === "admin" ? paths.admin.dashboard : paths.company.dashboard;
}

export function ProtectedRoute({ role, children }: { role: UserRole; children: ReactNode }) {
  const { user, initializing } = useAuth();
  const location = useLocation();
  if (initializing) return <FullPageLoader />;
  if (!user) return <Navigate to={role === "admin" ? paths.adminLogin : paths.login} replace state={{ from: location.pathname + location.search }} />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  if (user.emailVerified === false) return <Navigate to={paths.verifyEmail} replace />;
  return <>{children}</>;
}

/** Login and registration pages: signed-in users go straight to their workspace. */
export function GuestRoute({ children }: { children: ReactNode }) {
  const { user, initializing } = useAuth();
  if (initializing) return <FullPageLoader />;
  if (user) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

export function RootRedirect() {
  const { user, initializing } = useAuth();
  if (initializing) return <FullPageLoader />;
  return <Navigate to={user ? homeFor(user.role) : paths.login} replace />;
}
