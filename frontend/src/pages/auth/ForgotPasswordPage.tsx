import { KeyRound } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { useToast } from "@/components/ui/toast";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { validatePassword } from "@/lib/validation";
import { paths } from "@/routes/paths";
import { authService } from "@/services";
import { errorMessage } from "@/services/http";

/** Forgot password: e-mail → 6-digit code + new password. */
export default function ForgotPasswordPage() {
  useDocumentTitle("Reset password");
  const { toast } = useToast();
  const navigate = useNavigate();
  const [step, setStep] = useState<"email" | "code">("email");
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [info, setInfo] = useState<string>();
  const [busy, setBusy] = useState(false);

  const sendCode = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setErrors({ email: "Enter your account e-mail address." });
    setErrors({});
    setBusy(true);
    try {
      setInfo(await authService.forgotPassword(email.trim()));
      setStep("code");
    } catch (err) {
      setErrors({ email: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  const reset = async (e: FormEvent) => {
    e.preventDefault();
    const next = {
      code: /^\d{6}$/.test(code.trim()) ? undefined : "Enter the 6-digit code from the e-mail.",
      password: validatePassword(password),
      confirm: confirm === password ? undefined : "The passwords do not match.",
    };
    setErrors(next);
    if (next.code || next.password || next.confirm) return;
    setBusy(true);
    try {
      const msg = await authService.resetPassword(email.trim(), code.trim(), password);
      toast({ tone: "success", title: "Password changed", description: msg });
      navigate(paths.login, { replace: true });
    } catch (err) {
      setErrors({ code: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout>
      <div className="flex size-11 items-center justify-center rounded-full bg-sage-100">
        <KeyRound className="size-5 text-primary" aria-hidden />
      </div>
      <h1 className="mt-4 text-2xl font-semibold tracking-tight">Reset your password</h1>
      <p className="mt-1 text-sm text-muted-foreground">
        {step === "email" ? "Enter your account e-mail. We will send a 6-digit code." : "Enter the code from the e-mail and choose a new password."}
      </p>

      {step === "email" ? (
        <form onSubmit={sendCode} className="mt-8 space-y-4" noValidate>
          <FormField label="E-mail" error={errors.email}>
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" autoFocus />
          </FormField>
          <Button type="submit" className="w-full" loading={busy}>
            Send code
          </Button>
        </form>
      ) : (
        <form onSubmit={reset} className="mt-8 space-y-4" noValidate>
          {info && <Alert variant="info" className="text-[13px]">{info}</Alert>}
          <FormField label="Code" error={errors.code}>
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
          <FormField label="New password" error={errors.password} hint="At least 8 characters with a letter and a number.">
            <PasswordInput value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
          </FormField>
          <FormField label="Repeat new password" error={errors.confirm}>
            <PasswordInput value={confirm} onChange={(e) => setConfirm(e.target.value)} autoComplete="new-password" />
          </FormField>
          <Button type="submit" className="w-full" loading={busy}>
            Change password
          </Button>
          <Button type="button" variant="link" className="w-full" onClick={() => sendCode()} disabled={busy}>
            Send a new code
          </Button>
        </form>
      )}
      <p className="mt-6 text-center text-sm text-muted-foreground">
        <Link to={paths.login} className="font-medium text-primary hover:underline">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
