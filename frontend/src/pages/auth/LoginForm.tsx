import { LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { useAuth } from "@/context/AuthContext";
import { hasErrors, validateEmail } from "@/lib/validation";
import { homeFor } from "@/routes/ProtectedRoute";
import { errorMessage } from "@/services/http";
import type { UserRole } from "@/types/auth";

interface Props {
  role: UserRole;
  demoEmail?: string;
  demoPassword?: string;
}

export function LoginForm({ role, demoEmail, demoPassword }: Props) {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const next = { email: validateEmail(email), password: password ? undefined : "Password is required." };
    setErrors(next);
    setFormError(null);
    if (hasErrors(next)) return;
    setSubmitting(true);
    try {
      const user = await login({ email: email.trim(), password }, role);
      const from = (location.state as { from?: string } | null)?.from;
      navigate(from && from.startsWith(homeFor(user.role)) ? from : homeFor(user.role), { replace: true });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      {formError && <Alert variant="danger">{formError}</Alert>}
      <FormField label="Email" error={errors.email} required>
        <Input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
      </FormField>
      <FormField label="Password" error={errors.password} required>
        <PasswordInput autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
      </FormField>
      <Button type="submit" className="w-full" size="lg" loading={submitting}>
        {!submitting && <LogIn />} Sign in
      </Button>
      {demoEmail && demoPassword && (
        <button
          type="button"
          onClick={() => {
            setEmail(demoEmail);
            setPassword(demoPassword);
            setErrors({});
          }}
          className="w-full rounded-lg border border-dashed border-softblue-300 bg-softblue-50/70 px-3 py-2.5 text-left text-[12.5px] text-softblue-700 hover:bg-softblue-50"
        >
          <span className="font-semibold">Demo account</span> — {demoEmail} / {demoPassword}
          <span className="block text-[11.5px] opacity-80">Click to fill the form. Demo accounts exist only in demo mode.</span>
        </button>
      )}
    </form>
  );
}
