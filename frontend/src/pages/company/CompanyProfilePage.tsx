import { BadgeCheck, Briefcase, Building2, Landmark, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useLocation } from "react-router-dom";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatBdt, formatDate } from "@/lib/format";
import { hasErrors, required } from "@/lib/validation";
import { companyService } from "@/services";
import { errorMessage } from "@/services/http";
import { COMPANY_TYPES, CREDENTIAL_TYPE_LABELS, DISTRICTS, type Company, type CredentialType } from "@/types/company";
import { DOMAINS, MATCHING_DOMAINS, type Domain } from "@/types/tender";

type DialogKind = "project" | "financial" | "credential" | null;
const THIS_YEAR = new Date().getFullYear();

export default function CompanyProfilePage() {
  const location = useLocation();
  const welcome = Boolean((location.state as { welcome?: boolean } | null)?.welcome);
  const { toast } = useToast();
  const profile = useAsync(() => companyService.getProfile());
  const [dialog, setDialog] = useState<DialogKind>(null);

  const apply = (c: Company, message: string) => {
    profile.setData(c);
    toast({ tone: "success", title: message });
  };

  const removeItem = async (fn: () => Promise<Company>, message: string) => {
    try {
      apply(await fn(), message);
    } catch (err) {
      toast({ tone: "error", title: "Could not update the profile", description: errorMessage(err) });
    }
  };

  return (
    <>
      <PageHeader
        title="Company Profile"
        description="Eligibility checks compare this information with each tender's reviewed requirements. Figures you enter are self-reported until you upload supporting documents."
        actions={profile.data && <Badge variant={profile.data.profileStatus === "complete" ? "success" : "warning"}>Profile {profile.data.profileStatus}</Badge>}
      />
      {welcome && (
        <Alert variant="success" className="mb-5">
          <BadgeCheck aria-hidden />
          <p>Your account is ready. Complete your profile so eligibility checks can use your experience, finances and licences.</p>
        </Alert>
      )}

      {profile.error ? (
        <ErrorState message={profile.error} onRetry={profile.reload} />
      ) : profile.loading || !profile.data ? (
        <LoadingRows rows={6} />
      ) : (
        <div className="space-y-6">
          <DetailsForm company={profile.data} onSaved={(c) => apply(c, "Company details saved")} />

          <Section
            icon={<Briefcase className="size-4 text-primary" aria-hidden />}
            title="Past projects"
            description="Completed contracts, used for similar-experience requirements"
            onAdd={() => setDialog("project")}
            addLabel="Add project"
          >
            {profile.data.projects.length === 0 ? (
              <EmptyState title="No past projects" description="Add contracts your company has completed." className="py-8" />
            ) : (
              <ItemTable
                head={["Project", "Domain", "Contract value", "Completed", ""]}
                rows={profile.data.projects.map((p) => [
                  <span className="font-medium">{p.title}</span>,
                  p.domainId,
                  formatBdt(p.contractValueBdt),
                  formatDate(p.endDate),
                  <RemoveButton label={`Remove project ${p.title}`} onClick={() => removeItem(() => companyService.removeProject(p.id), "Project removed")} />,
                ])}
              />
            )}
          </Section>

          <Section
            icon={<Landmark className="size-4 text-primary" aria-hidden />}
            title="Financial information"
            description="Annual turnover and liquid assets by fiscal year (self-reported)"
            onAdd={() => setDialog("financial")}
            addLabel="Add fiscal year"
          >
            {profile.data.financials.length === 0 ? (
              <EmptyState title="No financial information" description="Add at least the latest fiscal year." className="py-8" />
            ) : (
              <ItemTable
                head={["Fiscal year", "Turnover", "Liquid assets", "Data", ""]}
                rows={[...profile.data.financials]
                  .sort((a, b) => b.fiscalYear.localeCompare(a.fiscalYear))
                  .map((f) => [
                    <span className="font-medium">FY {f.fiscalYear}</span>,
                    formatBdt(f.turnoverBdt),
                    formatBdt(f.liquidAssetsBdt),
                    <Badge variant="warning">Self-reported</Badge>,
                    <RemoveButton label={`Remove FY ${f.fiscalYear}`} onClick={() => removeItem(() => companyService.removeFinancial(f.id), "Fiscal year removed")} />,
                  ])}
              />
            )}
          </Section>

          <Section
            icon={<BadgeCheck className="size-4 text-primary" aria-hidden />}
            title="Licences and certifications"
            description="Upload copies in Company Documents to change “self-reported” to “proof uploaded”"
            onAdd={() => setDialog("credential")}
            addLabel="Add credential"
          >
            {profile.data.credentials.length === 0 ? (
              <EmptyState title="No licences or certifications" description="Add your trade licence, TIN, VAT registration and certifications." className="py-8" />
            ) : (
              <ItemTable
                head={["Credential", "Type", "Issued", "Expires", "Proof", ""]}
                rows={profile.data.credentials.map((c) => {
                  const expired = c.expiryDate !== null && new Date(c.expiryDate).getTime() < Date.now();
                  return [
                    <span className="font-medium">{c.name}</span>,
                    CREDENTIAL_TYPE_LABELS[c.credentialType],
                    formatDate(c.issueDate),
                    expired ? <Badge variant="danger">Expired {formatDate(c.expiryDate)}</Badge> : c.expiryDate ? formatDate(c.expiryDate) : "No expiry",
                    c.proofStatus === "uploaded" ? <Badge variant="success">Proof uploaded</Badge> : <Badge variant="warning">Self-reported</Badge>,
                    <RemoveButton label={`Remove ${c.name}`} onClick={() => removeItem(() => companyService.removeCredential(c.id), "Credential removed")} />,
                  ];
                })}
              />
            )}
          </Section>
          <DemoNotice>Profile changes are saved to this browser only in demo mode.</DemoNotice>
        </div>
      )}

      {dialog === "project" && <ProjectDialog open onClose={() => setDialog(null)} onSaved={(c) => apply(c, "Project added")} />}
      {dialog === "financial" && <FinancialDialog open onClose={() => setDialog(null)} onSaved={(c) => apply(c, "Fiscal year added")} />}
      {dialog === "credential" && <CredentialDialog open onClose={() => setDialog(null)} onSaved={(c) => apply(c, "Credential added")} />}
    </>
  );
}

/* ------------------------------------------------------------- sections */

function DetailsForm({ company, onSaved }: { company: Company; onSaved: (c: Company) => void }) {
  const [form, setForm] = useState({
    legalName: company.legalName,
    companyType: company.companyType,
    district: company.district,
    yearEstablished: company.yearEstablished?.toString() ?? "",
    domains: company.domains,
  });
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const toggleDomain = (d: Domain) => setForm((f) => ({ ...f, domains: f.domains.includes(d) ? f.domains.filter((x) => x !== d) : [...f.domains, d] }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const year = Number(form.yearEstablished);
    const next = {
      legalName: required(form.legalName, "Legal name"),
      companyType: required(form.companyType, "Company type"),
      district: required(form.district, "District"),
      yearEstablished: !form.yearEstablished ? "Year established is required." : !Number.isInteger(year) || year < 1950 || year > THIS_YEAR ? `Enter a year between 1950 and ${THIS_YEAR}.` : undefined,
      domains: form.domains.length === 0 ? "Select at least one business domain." : undefined,
    };
    setErrors(next);
    setFormError(null);
    if (hasErrors(next)) return;
    setSaving(true);
    try {
      onSaved(await companyService.updateDetails({ legalName: form.legalName.trim(), companyType: form.companyType, district: form.district, yearEstablished: year, domains: form.domains }));
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <form onSubmit={submit} noValidate>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="size-4 text-primary" aria-hidden /> Company details
          </CardTitle>
          <CardDescription>Basic information and the procurement domains you work in</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {formError && <Alert variant="danger">{formError}</Alert>}
          <div className="grid gap-4 md:grid-cols-2">
            <FormField label="Legal name" error={errors.legalName} required className="md:col-span-2">
              <Input value={form.legalName} onChange={(e) => setForm({ ...form, legalName: e.target.value })} />
            </FormField>
            <FormField label="Company type" error={errors.companyType} required>
              <Select value={form.companyType} onChange={(e) => setForm({ ...form, companyType: e.target.value })}>
                <option value="">Select…</option>
                {COMPANY_TYPES.map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </Select>
            </FormField>
            <FormField label="District" error={errors.district} required>
              <Select value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })}>
                <option value="">Select…</option>
                {DISTRICTS.map((d) => (
                  <option key={d}>{d}</option>
                ))}
              </Select>
            </FormField>
            <FormField label="Year established" error={errors.yearEstablished} required>
              <Input type="number" inputMode="numeric" min={1950} max={THIS_YEAR} value={form.yearEstablished} onChange={(e) => setForm({ ...form, yearEstablished: e.target.value })} />
            </FormField>
          </div>
          <fieldset>
            <legend className="text-[13px] font-medium">
              Business domains <span className="text-destructive">*</span>
            </legend>
            <p className="mb-2 text-xs text-muted-foreground">Eligibility checks compare your projects in the tender's own domain, so add projects with the right domain.</p>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {DOMAINS.map((d) => (
                <label key={d} className="flex items-center gap-2.5 rounded-lg border px-3 py-2 text-[13px] hover:bg-sage-25">
                  <Checkbox checked={form.domains.includes(d)} onChange={() => toggleDomain(d)} />
                  <span className="flex-1">{d}</span>
                  {MATCHING_DOMAINS.includes(d) && <Badge variant="info">Matching</Badge>}
                </label>
              ))}
            </div>
            {errors.domains && <p className="mt-1 text-xs text-destructive">{errors.domains}</p>}
          </fieldset>
        </CardContent>
        <CardFooter className="justify-end">
          <Button type="submit" loading={saving}>
            Save details
          </Button>
        </CardFooter>
      </form>
    </Card>
  );
}

function Section({ icon, title, description, onAdd, addLabel, children }: { icon: ReactNode; title: string; description: string; onAdd: () => void; addLabel: string; children: ReactNode }) {
  return (
    <Card>
      <CardHeader className="flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            {icon} {title}
          </CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        <Button variant="outline" size="sm" onClick={onAdd}>
          <Plus /> {addLabel}
        </Button>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function ItemTable({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-[13px]">
        <thead className="bg-sage-25">
          <tr className="border-b">
            {head.map((h, i) => (
              <th key={i} className="whitespace-nowrap px-3 py-2 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              {r.map((c, j) => (
                <td key={j} className={j === r.length - 1 ? "px-3 py-2 text-right" : "px-3 py-2"}>
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button variant="ghost" size="icon-sm" onClick={onClick} aria-label={label}>
      <Trash2 className="text-muted-foreground" />
    </Button>
  );
}

/* --------------------------------------------------------------- dialogs */

/** Form state for an add-item dialog; each dialog is mounted fresh when opened, so state starts empty. */
function useDialogForm<T extends Record<string, string>>(initial: T) {
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return { form, setForm, errors, setErrors, saving, setSaving, error, setError };
}

function amount(v: string): number | null {
  const n = Number(v.replace(/,/g, ""));
  return v.trim() && Number.isFinite(n) && n >= 0 ? n : null;
}

interface DialogProps {
  open: boolean;
  onClose: () => void;
  onSaved: (c: Company) => void;
}

function DialogFooter({ onClose, saving, formId, label }: { onClose: () => void; saving: boolean; formId: string; label: string }) {
  return (
    <>
      <Button variant="outline" onClick={onClose} disabled={saving}>
        Cancel
      </Button>
      <Button type="submit" form={formId} loading={saving}>
        {label}
      </Button>
    </>
  );
}

function ProjectDialog({ open, onClose, onSaved }: DialogProps) {
  const f = useDialogForm({ title: "", domainId: "Software", value: "", endDate: "" });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const value = amount(f.form.value);
    const next = {
      title: required(f.form.title, "Project title"),
      value: value === null || value === 0 ? "Enter the contract value in BDT." : undefined,
      endDate: !f.form.endDate ? "Completion date is required." : new Date(f.form.endDate).getTime() > Date.now() ? "Use the completion date of a finished contract." : undefined,
    };
    f.setErrors(next);
    if (hasErrors(next)) return;
    f.setSaving(true);
    try {
      onSaved(await companyService.addProject({ title: f.form.title.trim(), domainId: f.form.domainId as Domain, contractValueBdt: value!, endDate: f.form.endDate }));
      onClose();
    } catch (err) {
      f.setError(errorMessage(err));
    } finally {
      f.setSaving(false);
    }
  };
  return (
    <Dialog open={open} onClose={onClose} title="Add past project" description="A completed contract your company delivered" footer={<DialogFooter onClose={onClose} saving={f.saving} formId="project-form" label="Add project" />}>
      <form id="project-form" onSubmit={submit} noValidate className="space-y-4">
        {f.error && <Alert variant="danger">{f.error}</Alert>}
        <FormField label="Project title" error={f.errors.title} required>
          <Input value={f.form.title} onChange={(e) => f.setForm({ ...f.form, title: e.target.value })} />
        </FormField>
        <FormField label="Domain" required>
          <Select value={f.form.domainId} onChange={(e) => f.setForm({ ...f.form, domainId: e.target.value })}>
            {DOMAINS.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </Select>
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Contract value (BDT)" error={f.errors.value} required>
            <Input inputMode="numeric" value={f.form.value} onChange={(e) => f.setForm({ ...f.form, value: e.target.value })} placeholder="e.g. 5000000" />
          </FormField>
          <FormField label="Completion date" error={f.errors.endDate} required>
            <Input type="date" value={f.form.endDate} onChange={(e) => f.setForm({ ...f.form, endDate: e.target.value })} />
          </FormField>
        </div>
      </form>
    </Dialog>
  );
}

function FinancialDialog({ open, onClose, onSaved }: DialogProps) {
  const f = useDialogForm({ fiscalYear: "", turnover: "", liquid: "" });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const turnover = amount(f.form.turnover);
    const liquid = amount(f.form.liquid);
    const fy = f.form.fiscalYear.trim();
    const m = /^(\d{4})-(\d{2})$/.exec(fy);
    const next = {
      fiscalYear: !m ? "Use the format YYYY-YY, e.g. 2024-25." : (Number(m[1]) + 1) % 100 !== Number(m[2]) ? "The second year must follow the first, e.g. 2024-25." : undefined,
      turnover: turnover === null ? "Enter annual turnover in BDT." : undefined,
      liquid: liquid === null ? "Enter liquid assets in BDT." : undefined,
    };
    f.setErrors(next);
    if (hasErrors(next)) return;
    f.setSaving(true);
    try {
      onSaved(await companyService.addFinancial({ fiscalYear: fy, turnoverBdt: turnover!, liquidAssetsBdt: liquid! }));
      onClose();
    } catch (err) {
      f.setError(errorMessage(err));
    } finally {
      f.setSaving(false);
    }
  };
  return (
    <Dialog open={open} onClose={onClose} title="Add fiscal year" description="Figures are marked self-reported until an audited statement is uploaded" footer={<DialogFooter onClose={onClose} saving={f.saving} formId="fin-form" label="Add fiscal year" />}>
      <form id="fin-form" onSubmit={submit} noValidate className="space-y-4">
        {f.error && <Alert variant="danger">{f.error}</Alert>}
        <FormField label="Fiscal year" error={f.errors.fiscalYear} hint="Bangladesh fiscal year, July–June" required>
          <Input value={f.form.fiscalYear} onChange={(e) => f.setForm({ ...f.form, fiscalYear: e.target.value })} placeholder="2024-25" />
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Annual turnover (BDT)" error={f.errors.turnover} required>
            <Input inputMode="numeric" value={f.form.turnover} onChange={(e) => f.setForm({ ...f.form, turnover: e.target.value })} />
          </FormField>
          <FormField label="Liquid assets (BDT)" error={f.errors.liquid} required>
            <Input inputMode="numeric" value={f.form.liquid} onChange={(e) => f.setForm({ ...f.form, liquid: e.target.value })} />
          </FormField>
        </div>
      </form>
    </Dialog>
  );
}

function CredentialDialog({ open, onClose, onSaved }: DialogProps) {
  const f = useDialogForm({ credentialType: "trade_licence", name: "", issueDate: "", expiryDate: "" });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const next = {
      name: required(f.form.name, "Name"),
      issueDate: !f.form.issueDate ? "Issue date is required." : undefined,
      expiryDate: f.form.expiryDate && f.form.issueDate && f.form.expiryDate <= f.form.issueDate ? "Expiry must be after the issue date." : undefined,
    };
    f.setErrors(next);
    if (hasErrors(next)) return;
    f.setSaving(true);
    try {
      onSaved(
        await companyService.addCredential({
          credentialType: f.form.credentialType as CredentialType,
          name: f.form.name.trim(),
          issueDate: f.form.issueDate,
          expiryDate: f.form.expiryDate || null,
        }),
      );
      onClose();
    } catch (err) {
      f.setError(errorMessage(err));
    } finally {
      f.setSaving(false);
    }
  };
  return (
    <Dialog open={open} onClose={onClose} title="Add licence or certification" footer={<DialogFooter onClose={onClose} saving={f.saving} formId="cred-form" label="Add credential" />}>
      <form id="cred-form" onSubmit={submit} noValidate className="space-y-4">
        {f.error && <Alert variant="danger">{f.error}</Alert>}
        <FormField label="Type" required>
          <Select value={f.form.credentialType} onChange={(e) => f.setForm({ ...f.form, credentialType: e.target.value })}>
            {Object.entries(CREDENTIAL_TYPE_LABELS).map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField label="Name" error={f.errors.name} hint="e.g. Trade licence (DNCC) or ISO/IEC 27001" required>
          <Input value={f.form.name} onChange={(e) => f.setForm({ ...f.form, name: e.target.value })} />
        </FormField>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField label="Issue date" error={f.errors.issueDate} required>
            <Input type="date" value={f.form.issueDate} onChange={(e) => f.setForm({ ...f.form, issueDate: e.target.value })} />
          </FormField>
          <FormField label="Expiry date" error={f.errors.expiryDate} hint="Leave empty if it does not expire">
            <Input type="date" value={f.form.expiryDate} onChange={(e) => f.setForm({ ...f.form, expiryDate: e.target.value })} />
          </FormField>
        </div>
      </form>
    </Dialog>
  );
}
