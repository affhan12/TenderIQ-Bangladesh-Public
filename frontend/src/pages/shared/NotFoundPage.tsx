import { Compass } from "lucide-react";
import { ButtonLink } from "@/components/ui/button-link";
import { Logo } from "@/components/layout/Logo";
import { useAuth } from "@/context/AuthContext";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { homeFor } from "@/routes/ProtectedRoute";
import { paths } from "@/routes/paths";

export default function NotFoundPage() {
  useDocumentTitle("Page not found");
  const { user } = useAuth();
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-6 bg-background px-4 text-center">
      <Logo />
      <div>
        <Compass className="mx-auto size-10 text-sage-400" aria-hidden />
        <h1 className="mt-3 text-2xl font-semibold tracking-tight">Page not found</h1>
        <p className="mt-1 text-sm text-muted-foreground">The page you were looking for does not exist or has moved.</p>
      </div>
      <ButtonLink to={user ? homeFor(user.role) : paths.login}>Go to {user ? "your dashboard" : "sign in"}</ButtonLink>
    </div>
  );
}
