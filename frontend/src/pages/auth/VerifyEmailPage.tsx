import { MailCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { FullPageLoader } from "@/components/layout/FullPageLoader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useAuth } from "@/context/AuthContext";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { homeFor } from "@/routes/ProtectedRoute";
import { paths } from "@/routes/paths";
import { authService } from "@/services";
import { errorMessage } from "@/services/http";

const RESEND_SECONDS = 60;

/** After registration: enter the 6-digit code sent to the account's e-mail address. */
export default function VerifyEmailPage() {
  useDocumentTitle("Verify your e-mail");
  const { user, initializing, verifyEmail, logout } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [error, setError] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(RESEND_SECONDS);

  useEffect(() => {
    if (wait <= 0) return;
    const t = window.setTimeout(() => setWait((w) => w - 1), 1000);
    return () => window.clearTimeout(t);
  }, [wait]);

  if (initializing) return <FullPageLoader />;
  if (!user) return <Navigate to={paths.login} replace />;
  if (user.emailVerified !== false) return <Navigate to={homeFor(user.role)} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!/^\d{6}$/.test(code.trim())) return setError("Enter the 6-digit code from the e-mail.");
    setError(undefined);
    setBusy(true);
    try {
      const u = await verifyEmail(code.trim());
      toast({ tone: "success", title: "E-mail verified", description: "Welcome to TenderIQ." });
      navigate(homeFor(u.role), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    try {
      const msg = await authService.resendVerification();
      toast({ tone: "success", title: "Code sent", description: msg });
      setWait(RESEND_SECONDS);
    } catch (err) {
      toast({ tone: "error", title: "Could not send the code", description: errorMessage(err) });
    }
  };

  return (
    <AuthLayout>
      <div className="flex size-11 items-center justify-center rounded-full bg-sage-100">
        <MailCheck className="size-5 text-primary" aria-hidden />
      </div>
      <h1 className="mt-4 text-2xl font-semibold tracking-tight">Check your e-mail</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        We sent a 6-digit code to <span className="font-medium text-foreground">{user.email}</span>. It is valid for 10 minutes.
      </p>
      <form onSubmit={submit} className="mt-8 space-y-4" noValidate>
        <FormField label="Verification code" error={error}>
          <Input
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/[^\d]/g, "").slice(0, 6))}
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="123456"
            className="text-center text-lg tracking-[0.4em]"
            autoFocus
          />
        </FormField>
        <Button type="submit" className="w-full" loading={busy}>
          Verify e-mail
        </Button>
      </form>
      <div className="mt-6 flex items-center justify-between text-sm">
        <Button variant="link" onClick={resend} disabled={wait > 0}>
          {wait > 0 ? `Send a new code in ${wait}s` : "Send a new code"}
        </Button>
        <Button variant="link" className="text-muted-foreground" onClick={() => void logout().then(() => navigate(paths.login, { replace: true }))}>
          Sign out
        </Button>
      </div>
      <Alert variant="info" className="mt-6 text-[13px]">
        No e-mail? Check the spam folder. The code comes from the address set in the server's e-mail settings.
      </Alert>
    </AuthLayout>
  );
}
