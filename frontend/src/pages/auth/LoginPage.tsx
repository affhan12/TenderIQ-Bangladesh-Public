import { Link } from "react-router-dom";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { DEMO_CREDENTIALS } from "@/mocks/credentials";
import { paths } from "@/routes/paths";
import { isDemoMode } from "@/services";
import { LoginForm } from "./LoginForm";

export default function LoginPage() {
  useDocumentTitle("Sign in");
  return (
    <AuthLayout>
      <h1 className="text-2xl font-semibold tracking-tight">Sign in to your company account</h1>
      <p className="mt-1 text-sm text-muted-foreground">Discover tenders and check preliminary eligibility.</p>
      <div className="mt-8">
        <LoginForm
          role="company_user"
          demoEmail={isDemoMode ? DEMO_CREDENTIALS.company.email : undefined}
          demoPassword={isDemoMode ? DEMO_CREDENTIALS.company.password : undefined}
        />
      </div>
      <p className="mt-4 text-right text-sm">
        <Link to={paths.forgotPassword} className="font-medium text-primary hover:underline">
          Forgot password?
        </Link>
      </p>
      <p className="mt-6 text-center text-sm text-muted-foreground">
        New to TenderIQ?{" "}
        <Link to={paths.register} className="font-medium text-primary hover:underline">
          Create a company account
        </Link>
      </p>
      <p className="mt-3 text-center text-xs text-muted-foreground">
        Administrator?{" "}
        <Link to={paths.adminLogin} className="font-medium text-foreground hover:underline">
          Admin sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
