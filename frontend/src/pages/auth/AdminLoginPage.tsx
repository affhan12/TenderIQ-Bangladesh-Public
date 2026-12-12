import { ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Badge } from "@/components/ui/badge";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { DEMO_CREDENTIALS } from "@/mocks/credentials";
import { paths } from "@/routes/paths";
import { isDemoMode } from "@/services";
import { LoginForm } from "./LoginForm";

export default function AdminLoginPage() {
  useDocumentTitle("Admin sign in");
  return (
    <AuthLayout variant="admin">
      <Badge variant="dark" className="mb-3">
        <ShieldCheck aria-hidden /> Administrator
      </Badge>
      <h1 className="text-2xl font-semibold tracking-tight">Admin sign in</h1>
      <p className="mt-1 text-sm text-muted-foreground">Manage tender data, PDFs, requirement reviews and company users.</p>
      <div className="mt-8">
        <LoginForm
          role="admin"
          demoEmail={isDemoMode ? DEMO_CREDENTIALS.admin.email : undefined}
          demoPassword={isDemoMode ? DEMO_CREDENTIALS.admin.password : undefined}
        />
      </div>
      <p className="mt-4 text-right text-sm">
        <Link to={paths.forgotPassword} className="font-medium text-primary hover:underline">
          Forgot password?
        </Link>
      </p>
      <p className="mt-6 text-center text-xs text-muted-foreground">
        Company user?{" "}
        <Link to={paths.login} className="font-medium text-foreground hover:underline">
          Company sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
