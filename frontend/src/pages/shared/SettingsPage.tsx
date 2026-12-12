import { KeyRound, LogOut, Mail, RotateCcw, Server, UserRound } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { PageHeader } from "@/components/common/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { env } from "@/config/env";
import { useAuth } from "@/context/AuthContext";
import { useAsync } from "@/hooks/useAsync";
import { formatDate } from "@/lib/format";
import { hasErrors, validatePassword } from "@/lib/validation";
import { resetDemoState } from "@/mocks/store";
import { paths } from "@/routes/paths";
import { authService, companyService, isDemoMode } from "@/services";
import { errorMessage } from "@/services/http";

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { toast } = useToast();
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const isAdmin = user?.role === "admin";

  const changePassword = async (e: FormEvent) => {
    e.preventDefault();
    const next = {
      current: form.current ? undefined : "Enter your current password.",
      next: validatePassword(form.next) ?? (form.next === form.current ? "Choose a password different from the current one." : undefined),
      confirm: form.confirm !== form.next ? "Passwords do not match." : undefined,
    };
    setErrors(next);
    setFormError(null);
    if (hasErrors(next)) return;
    setSaving(true);
    try {
      await authService.changePassword({ currentPassword: form.current, newPassword: form.next });
      setForm({ current: "", next: "", confirm: "" });
      toast({ tone: "success", title: "Password changed" });
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const signOut = async () => {
    await logout();
    navigate(isAdmin ? paths.adminLogin : paths.login, { replace: true });
  };

  return (
    <>
      <PageHeader title="Settings" description="Your account, password and session." />
      <div className="grid gap-6 lg:grid-cols-2">
        {!isAdmin && <EmailNotificationsCard />}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <UserRound className="size-4 text-primary" aria-hidden /> Account
            </CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="space-y-3 text-sm">
              <Row label="Email" value={user?.email} />
              <Row label="Role" value={<Badge variant={isAdmin ? "dark" : "info"}>{isAdmin ? "Administrator" : "Company user"}</Badge>} />
              <Row label="Status" value={<Badge variant={user?.isActive ? "success" : "danger"}>{user?.isActive ? "Active" : "Inactive"}</Badge>} />
              <Row label="Member since" value={formatDate(user?.createdAt)} />
            </dl>
          </CardContent>
          <CardFooter className="justify-end">
            <Button variant="outline" onClick={signOut}>
              <LogOut /> Sign out
            </Button>
          </CardFooter>
        </Card>

        <Card>
          <form onSubmit={changePassword} noValidate>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <KeyRound className="size-4 text-primary" aria-hidden /> Change password
              </CardTitle>
              <CardDescription>At least 8 characters with a letter and a number</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {formError && <Alert variant="danger">{formError}</Alert>}
              <FormField label="Current password" error={errors.current} required>
                <Input type="password" autoComplete="current-password" value={form.current} onChange={(e) => setForm({ ...form, current: e.target.value })} />
              </FormField>
              <FormField label="New password" error={errors.next} required>
                <Input type="password" autoComplete="new-password" value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })} />
              </FormField>
              <FormField label="Confirm new password" error={errors.confirm} required>
                <Input type="password" autoComplete="new-password" value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })} />
              </FormField>
            </CardContent>
            <CardFooter className="justify-end">
              <Button type="submit" loading={saving}>
                Update password
              </Button>
            </CardFooter>
          </form>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="size-4 text-primary" aria-hidden /> Connection
            </CardTitle>
            <CardDescription>How this frontend reaches the TenderIQ backend</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <Row label="Mode" value={isDemoMode ? <Badge variant="info">Demo mode (browser-only data)</Badge> : <Badge variant="success">Connected to backend</Badge>} />
              <Row label="API base URL" value={<code className="rounded bg-sage-100 px-1.5 py-0.5 text-xs">{env.apiBaseUrl}</code>} />
            </dl>
            {isDemoMode && (
              <div className="flex flex-col gap-3 rounded-lg border border-dashed border-softblue-300 bg-softblue-50/60 p-4 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-[13px] text-softblue-700">Demo data is stored in this browser. Resetting restores the original demo accounts, profile, tenders and results.</p>
                <Button variant="outline" size="sm" onClick={() => setResetOpen(true)} className="shrink-0">
                  <RotateCcw /> Reset demo data
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <ConfirmDialog
        open={resetOpen}
        title="Reset demo data?"
        description="All demo changes in this browser (profile, documents, tracked tenders, reviews) are discarded."
        confirmLabel="Reset"
        destructive
        onConfirm={() => {
          resetDemoState();
          setResetOpen(false);
          toast({ tone: "success", title: "Demo data reset" });
          navigate(isAdmin ? paths.admin.dashboard : paths.company.dashboard);
        }}
        onClose={() => setResetOpen(false)}
      />
    </>
  );
}

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b pb-3 last:border-0 last:pb-0">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium">{value ?? "—"}</dd>
    </div>
  );
}

function EmailNotificationsCard() {
  const { toast } = useToast();
  const setting = useAsync(() => companyService.getEmailNotifications(), []);
  const [saving, setSaving] = useState(false);
  const change = async (enabled: boolean) => {
    setSaving(true);
    try {
      setting.setData(await companyService.setEmailNotifications(enabled));
      toast({ tone: "success", title: enabled ? "E-mail digest on" : "E-mail digest off" });
    } catch (err) {
      toast({ tone: "error", title: "Could not save", description: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Mail className="size-4 text-primary" aria-hidden /> E-mail notifications
        </CardTitle>
        <CardDescription>A digest to your account e-mail: tracked tenders closing within 3 days, new tenders in your domains and your top recommendations.</CardDescription>
      </CardHeader>
      <CardContent className="flex items-center justify-between gap-4 text-[13px]">
        <span>{setting.data ? "On" : setting.loading ? "Loading…" : "Off"}</span>
        <Switch checked={Boolean(setting.data)} onCheckedChange={change} disabled={setting.loading || saving} label="E-mail notifications" />
      </CardContent>
    </Card>
  );
}
