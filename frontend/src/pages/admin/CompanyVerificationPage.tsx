import { BadgeCheck, Building2, Check, Eye, X } from "lucide-react";
import { useState } from "react";
import { ReviewBadge } from "@/components/company/VerificationStatus";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Tabs } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatBytes, formatDateTime } from "@/lib/format";
import { adminService } from "@/services";
import { errorMessage } from "@/services/http";
import { FILE_PURPOSE_LABELS, type CompanyFile, type CompanyVerificationRow, type VerificationStatus } from "@/types/company";

const STATUS_BADGE: Record<VerificationStatus, { text: string; variant: "success" | "warning" | "danger" | "neutral" }> = {
  verified: { text: "Verified", variant: "success" },
  pending: { text: "Waiting for review", variant: "warning" },
  rejected: { text: "Rejected", variant: "danger" },
  unverified: { text: "Documents missing", variant: "neutral" },
};

type Filter = "all" | VerificationStatus;

/** Administrator: check each company's trade licence and TIN (and VAT if uploaded) before it can act. */
export default function CompanyVerificationPage() {
  const { toast } = useToast();
  const [filter, setFilter] = useState<Filter>("pending");
  const list = useAsync(() => adminService.companyVerification(filter === "all" ? undefined : filter), [filter]);
  const [busy, setBusy] = useState<string | null>(null);
  const [rejecting, setRejecting] = useState<CompanyFile | null>(null);
  const [note, setNote] = useState("");
  const [noteError, setNoteError] = useState<string>();

  const decide = async (doc: CompanyFile, decision: "approved" | "rejected", reason?: string) => {
    setBusy(doc.id);
    try {
      const row = await adminService.reviewCompanyDocument(doc.id, decision, reason);
      list.setData((rows) => (rows ?? []).map((r) => (r.companyId === row.companyId ? row : r)));
      toast({
        tone: "success",
        title: decision === "approved" ? "Document approved" : "Document rejected",
        description: row.verification.status === "verified" ? `${row.legalName} is now verified. The company was e-mailed.` : "The company was e-mailed.",
      });
      return true;
    } catch (err) {
      toast({ tone: "error", title: "Could not save", description: errorMessage(err) });
      return false;
    } finally {
      setBusy(null);
    }
  };

  const view = async (doc: CompanyFile) => {
    try {
      await adminService.openCompanyDocument(doc.id);
    } catch (err) {
      toast({ tone: "error", title: "Could not open the file", description: errorMessage(err) });
    }
  };

  const confirmReject = async () => {
    if (!rejecting) return;
    if (!note.trim()) return setNoteError("Tell the company what is wrong, e.g. “The licence has expired”.");
    if (await decide(rejecting, "rejected", note.trim())) {
      setRejecting(null);
      setNote("");
      setNoteError(undefined);
    }
  };

  return (
    <>
      <PageHeader
        title="Company Verification"
        description="Open each company's trade licence and TIN certificate and approve them if they are genuine and current. Until both are approved the company can only browse."
      />
      <Tabs
        value={filter}
        onChange={(v) => setFilter(v as Filter)}
        ariaLabel="Filter companies by verification status"
        className="mb-4"
        items={[
          { value: "pending", label: "Waiting for review" },
          { value: "rejected", label: "Rejected" },
          { value: "unverified", label: "Documents missing" },
          { value: "verified", label: "Verified" },
          { value: "all", label: "All" },
        ]}
      />

      {list.error ? (
        <ErrorState message={list.error} onRetry={list.reload} />
      ) : list.loading && !list.data ? (
        <LoadingRows rows={5} />
      ) : !list.data?.length ? (
        <EmptyState icon={BadgeCheck} title="Nothing here" description="No company is in this state." />
      ) : (
        <div className="space-y-4">
          {list.data.map((row: CompanyVerificationRow) => {
            const badge = STATUS_BADGE[row.verification.status];
            return (
              <Card key={row.companyId}>
                <CardContent className="space-y-4 pt-5">
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div className="flex min-w-0 items-start gap-3">
                      <Building2 className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden />
                      <div className="min-w-0">
                        <p className="font-medium">{row.legalName}</p>
                        <p className="text-xs text-muted-foreground">
                          {row.companyType} · {row.district} · {row.email ?? "no user"} · registered {formatDateTime(row.registeredAt)}
                        </p>
                      </div>
                    </div>
                    <Badge variant={badge.variant}>{badge.text}</Badge>
                  </div>

                  {row.documents.length === 0 ? (
                    <p className="text-[13px] text-muted-foreground">No trade licence, TIN or VAT document uploaded yet.</p>
                  ) : (
                    <ul className="divide-y rounded-lg border">
                      {row.documents.map((d) => (
                        <li key={d.id} className="flex flex-col gap-2 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2 text-[13px]">
                              <span className="font-medium">{FILE_PURPOSE_LABELS[d.filePurpose]}</span>
                              <ReviewBadge status={d.reviewStatus} />
                            </div>
                            <p className="truncate text-xs text-muted-foreground">
                              {d.fileName} · {formatBytes(d.sizeBytes)} · uploaded {formatDateTime(d.uploadedAt)}
                            </p>
                            {d.reviewNote && <p className="text-xs text-destructive">Reason: {d.reviewNote}</p>}
                          </div>
                          <div className="flex shrink-0 gap-2">
                            <Button variant="outline" size="sm" onClick={() => view(d)}>
                              <Eye /> View
                            </Button>
                            <Button size="sm" onClick={() => decide(d, "approved")} loading={busy === d.id} disabled={d.reviewStatus === "approved"}>
                              {busy !== d.id && <Check />} Approve
                            </Button>
                            <Button variant="outline" size="sm" onClick={() => setRejecting(d)} disabled={busy === d.id || d.reviewStatus === "rejected"}>
                              <X /> Reject
                            </Button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      <Dialog
        open={rejecting !== null}
        onClose={() => setRejecting(null)}
        title="Reject document"
        description="The company sees this reason and is asked to upload a correct copy."
        footer={
          <>
            <Button variant="outline" onClick={() => setRejecting(null)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={confirmReject} loading={busy === rejecting?.id}>
              Reject
            </Button>
          </>
        }
      >
        <FormField label="Reason" error={noteError} required>
          <Textarea value={note} onChange={(e) => setNote(e.target.value)} rows={3} maxLength={500} placeholder="e.g. The trade licence expired in June 2026." />
        </FormField>
      </Dialog>
    </>
  );
}
