import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useAuth } from "@/context/AuthContext";
import { useDocumentTitle } from "@/hooks/useDocumentTitle";
import { hasErrors, required, validateEmail, validatePassword } from "@/lib/validation";
import { paths } from "@/routes/paths";
import { ApiError, errorMessage } from "@/services/http";
import { COMPANY_TYPES, DISTRICTS } from "@/types/company";

const EMPTY = { legalName: "", companyType: "", district: "", email: "", password: "", confirm: "" };

export default function RegisterPage() {
  useDocumentTitle("Create account");
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY);
  const [accepted, setAccepted] = useState(false);
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const set = (key: keyof typeof EMPTY) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const next = {
      legalName: required(form.legalName, "Company legal name") ?? (form.legalName.trim().length < 3 ? "Enter the full legal name." : undefined),
      companyType: required(form.companyType, "Company type"),
      district: required(form.district, "District"),
      email: validateEmail(form.email),
      password: validatePassword(form.password),
      confirm: form.confirm !== form.password ? "Passwords do not match." : undefined,
      accepted: accepted ? undefined : "Please confirm you understand results are preliminary.",
    };
    setErrors(next);
    setFormError(null);
    if (hasErrors(next)) return;
    setSubmitting(true);
    try {
      await register({ legalName: form.legalName.trim(), companyType: form.companyType, district: form.district, email: form.email.trim(), password: form.password });
      navigate(paths.company.profile, { replace: true, state: { welcome: true } });
    } catch (err) {
      if (err instanceof ApiError && err.fieldErrors) setErrors((p) => ({ ...p, ...err.fieldErrors }));
      setFormError(errorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout>
      <h1 className="text-2xl font-semibold tracking-tight">Create a company account</h1>
      <p className="mt-1 text-sm text-muted-foreground">You can complete your profile — domains, past projects, financials and licences — after signing up.</p>
      <form onSubmit={submit} noValidate className="mt-8 space-y-4">
        {formError && <Alert variant="danger">{formError}</Alert>}
        <FormField label="Company legal name" error={errors.legalName} required>
          <Input value={form.legalName} onChange={set("legalName")} autoComplete="organization" placeholder="e.g. Example Technologies Ltd." />
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Company type" error={errors.companyType} required>
            <Select value={form.companyType} onChange={set("companyType")}>
              <option value="">Select…</option>
              {COMPANY_TYPES.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </Select>
          </FormField>
          <FormField label="District" error={errors.district} required>
            <Select value={form.district} onChange={set("district")}>
              <option value="">Select…</option>
              {DISTRICTS.map((d) => (
                <option key={d}>{d}</option>
              ))}
            </Select>
          </FormField>
        </div>
        <FormField label="Work email" error={errors.email} required>
          <Input type="email" value={form.email} onChange={set("email")} autoComplete="email" placeholder="you@company.com" />
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Password" error={errors.password} hint="8+ characters, a letter and a number." required>
            <Input type="password" value={form.password} onChange={set("password")} autoComplete="new-password" />
          </FormField>
          <FormField label="Confirm password" error={errors.confirm} required>
            <Input type="password" value={form.confirm} onChange={set("confirm")} autoComplete="new-password" />
          </FormField>
        </div>
        <div>
          <label className="flex items-start gap-2.5 text-[13px] text-muted-foreground">
            <Checkbox checked={accepted} onChange={(e) => setAccepted(e.target.checked)} className="mt-0.5" aria-invalid={Boolean(errors.accepted)} />
            <span>I understand that eligibility results are preliminary, based on the information I provide, and that TenderIQ does not submit bids to e-GP.</span>
          </label>
          {errors.accepted && <p className="mt-1 text-xs text-destructive">{errors.accepted}</p>}
        </div>
        <Button type="submit" size="lg" className="w-full" loading={submitting}>
          Create account
        </Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted-foreground">
        Already registered?{" "}
        <Link to={paths.login} className="font-medium text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  );
}
