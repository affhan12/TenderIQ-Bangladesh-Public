import { ClipboardCheck, FileUp, FilterX, Pencil, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { DomainSourceTag, RequirementSetBadge, TenderStatusBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { paths } from "@/routes/paths";
import { adminService, tenderService } from "@/services";
import { errorMessage } from "@/services/http";
import { DOMAINS, MATCHING_DOMAINS, type Domain, type Tender, type TenderSort, type TenderStatus } from "@/types/tender";

const PAGE_SIZE = 15;

const SORTS: { value: TenderSort; label: string }[] = [
  { value: "closing_soon", label: "Closing soonest" },
  { value: "closing_desc", label: "Closing latest" },
  { value: "published_desc", label: "Newest published" },
];

export default function TenderManagementPage() {
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const [text, setText] = useState(params.get("q") ?? "");
  const [editing, setEditing] = useState<Tender | null>(null);

  const query = useMemo(
    () => ({
      q: params.get("q") ?? "",
      domain: (params.get("domain") ?? "") as Domain | "",
      status: (params.get("status") ?? "") as TenderStatus | "",
      sort: (params.get("sort") ?? "closing_soon") as TenderSort,
      page: Number(params.get("page") ?? 1) || 1,
      pageSize: PAGE_SIZE,
    }),
    [params],
  );

  const set = (patch: Record<string, string>, resetPage = true) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    if (resetPage) next.delete("page");
    setParams(next, { replace: true });
  };

  // Keep the search box in step when the URL changes from outside (e.g. a tender link from the TiQO chat).
  useEffect(() => {
    setText(query.q);
  }, [query.q]);

  useEffect(() => {
    if (text === query.q) return;
    const t = window.setTimeout(() => set({ q: text.trim() }), 350);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  const list = useAsync(() => tenderService.list(query), [JSON.stringify(query)]);

  return (
    <>
      <PageHeader
        title="Tender Management"
        description="Tender records imported from the e-GP dataset. Correct a tender's domain, attach its PDF and open its requirement review."
        actions={
          <ButtonLink to={paths.admin.import} variant="outline">
            Import dataset
          </ButtonLink>
        }
      />

      <Card className="mb-4 p-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-sage-500" aria-hidden />
            <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Search title, organisation or e-GP ID" className="pl-9" aria-label="Search tenders" />
          </div>
          <Select value={query.domain} onChange={(e) => set({ domain: e.target.value })} aria-label="Filter by domain" className="md:w-60">
            <option value="">All domains</option>
            {DOMAINS.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </Select>
          <Select value={query.status} onChange={(e) => set({ status: e.target.value })} aria-label="Filter by status" className="md:w-40">
            <option value="">All statuses</option>
            <option value="open">Active (open)</option>
            <option value="closed">Closed</option>
          </Select>
          <Select value={query.sort} onChange={(e) => set({ sort: e.target.value === "closing_soon" ? "" : e.target.value })} aria-label="Sort tenders" className="md:w-48">
            {SORTS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </div>
      </Card>

      <Card className="overflow-hidden">
        {list.error ? (
          <div className="p-5">
            <ErrorState message={list.error} onRetry={list.reload} />
          </div>
        ) : list.loading && !list.data ? (
          <LoadingRows rows={8} className="p-5" />
        ) : list.data && list.data.items.length === 0 ? (
          <div className="p-5">
            <EmptyState
              icon={FilterX}
              title="No tenders found"
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setText("");
                    setParams(new URLSearchParams(), { replace: true });
                  }}
                >
                  Clear filters
                </Button>
              }
            />
          </div>
        ) : list.data ? (
          <div className={list.loading ? "opacity-60" : undefined}>
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Tender</TableHead>
                  <TableHead>Domain</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Requirements</TableHead>
                  <TableHead className="text-right">Actions</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {list.data.items.map((t) => {
                  const d = primaryDomain(t);
                  const inScope = d ? MATCHING_DOMAINS.includes(d) : false;
                  const source = t.domains.find((x) => x.source === "admin") ? "admin" : "portal";
                  return (
                    <TableRow key={t.id}>
                      <TableCell className="min-w-72 max-w-md">
                        <Link to={paths.admin.tender(t.id)} className="line-clamp-2 font-medium leading-snug hover:text-primary hover:underline">
                          {t.title}
                        </Link>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          e-GP {t.egpTenderId} · {t.procurementMethod}
                        </p>
                        <ClosingIn closingAt={t.closingAt} />
                      </TableCell>
                      <TableCell className="whitespace-nowrap">
                        <p className="text-[13px] font-medium">{d}</p>
                        <DomainSourceTag source={source} />
                      </TableCell>
                      <TableCell>
                        <TenderStatusBadge status={t.status} />
                      </TableCell>
                      <TableCell>{inScope ? <RequirementSetBadge status={t.requirementSetStatus} /> : <span className="text-xs text-muted-foreground">Not in matching scope</span>}</TableCell>
                      <TableCell>
                        <div className="flex justify-end gap-1">
                          <Button variant="ghost" size="icon-sm" onClick={() => setEditing(t)} aria-label={`Edit domain of tender ${t.egpTenderId}`} title="Edit domain">
                            <Pencil />
                          </Button>
                          <ButtonLink to={paths.admin.pdfUploadFor(t.id)} variant="ghost" size="icon-sm" aria-label={`Upload PDF for tender ${t.egpTenderId}`} title="Upload PDF">
                            <FileUp />
                          </ButtonLink>
                          <ButtonLink to={paths.admin.review(t.id)} variant="ghost" size="icon-sm" aria-label={`Review requirements of tender ${t.egpTenderId}`} title="Review requirements">
                            <ClipboardCheck />
                          </ButtonLink>
                        </div>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
            <div className="border-t p-4">
              <Pagination page={list.data.page} pageSize={list.data.pageSize} total={list.data.total} onPageChange={(p) => set({ page: String(p) }, false)} />
            </div>
          </div>
        ) : null}
      </Card>
      <DemoNotice className="mt-4">The table shows the 460-tender demo sample taken from the existing e-GP dataset.</DemoNotice>

      {editing && (
      <EditDomainDialog
        key={editing.id}
        tender={editing}
        onClose={() => setEditing(null)}
        onSaved={(t) => {
          list.setData((prev) => (prev ? { ...prev, items: prev.items.map((x) => (x.id === t.id ? t : x)) } : prev!));
          toast({ tone: "success", title: "Domain updated", description: `Tender ${t.egpTenderId} is now ${primaryDomain(t)}.` });
          setEditing(null);
        }}
      />
      )}
    </>
  );
}

export function EditDomainDialog({ tender, onClose, onSaved }: { tender: Tender; onClose: () => void; onSaved: (t: Tender) => void }) {
  const [domain, setDomain] = useState<Domain | "">(primaryDomain(tender) ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    if (!domain) return setError("Choose a domain.");
    setSaving(true);
    try {
      onSaved(await adminService.updateTenderDomain(tender.id, domain));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const portal = tender.domains.find((d) => d.source === "portal");
  return (
    <Dialog
      open
      onClose={onClose}
      title="Edit tender domain"
      description={`e-GP ${tender.egpTenderId}`}
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={save} loading={saving}>
            Save domain
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <p className="text-[13px] leading-relaxed">{tender.title}</p>
        {error && <Alert variant="danger">{error}</Alert>}
        <div className="rounded-lg border bg-sage-25 px-3 py-2 text-[13px]">
          <span className="text-muted-foreground">e-GP portal category: </span>
          <span className="font-medium">{portal?.domain ?? "—"}</span>
          <span className="text-muted-foreground"> (kept unchanged)</span>
        </div>
        <FormField label="Domain used by TenderIQ" hint="Saved as an administrator correction; the original portal category is preserved." required>
          <Select value={domain} onChange={(e) => setDomain(e.target.value as Domain)}>
            {DOMAINS.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </Select>
        </FormField>
      </div>
    </Dialog>
  );
}
