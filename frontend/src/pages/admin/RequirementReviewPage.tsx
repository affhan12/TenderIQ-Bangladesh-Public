import { Check, ClipboardCheck, FileSearch, FileUp, Pencil, ShieldCheck, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ReviewRequestsCard } from "@/components/admin/ReviewRequestsCard";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { RequirementSetBadge, ReviewStatusBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog } from "@/components/ui/dialog";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatBdt } from "@/lib/format";
import { cn } from "@/lib/utils";
import { required } from "@/lib/validation";
import { paths } from "@/routes/paths";
import { adminService, tenderService } from "@/services";
import { errorMessage } from "@/services/http";
import { REQUIREMENT_TYPE_LABELS, type Requirement, type RequirementUpdate } from "@/types/requirement";
import type { RequirementSetStatus } from "@/types/tender";

type QueueFilter = "pending_review" | "extracting" | "complete";
const MONEY_TYPES = new Set(["similar_contract", "turnover", "liquid_assets"]);

export default function RequirementReviewPage() {
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const selectedId = params.get("tender") ?? "";
  const queue = useAsync(() => adminService.listReviewQueue());
  const [filter, setFilter] = useState<QueueFilter>("pending_review");

  // A tender opened from another page may not be in the queue yet (e.g. no PDF).
  const selectedTender = useAsync(() => (selectedId ? tenderService.get(selectedId) : Promise.resolve(null)), [selectedId]);
  const requirements = useAsync(() => (selectedId ? adminService.listRequirements(selectedId) : Promise.resolve([] as Requirement[])), [selectedId]);
  const [busy, setBusy] = useState<string | null>(null);
  const [editing, setEditing] = useState<Requirement | null>(null);
  const [completing, setCompleting] = useState(false);

  useEffect(() => {
    if (selectedTender.data && ["pending_review", "extracting", "complete"].includes(selectedTender.data.requirementSetStatus)) {
      setFilter(selectedTender.data.requirementSetStatus as QueueFilter);
    }
  }, [selectedTender.data]);

  const select = (id: string) => {
    const next = new URLSearchParams(params);
    next.set("tender", id);
    setParams(next, { replace: true });
  };

  const setTenderStatus = (id: string, status: RequirementSetStatus) => {
    queue.setData((prev) => (prev ?? []).map((t) => (t.id === id ? { ...t, requirementSetStatus: status } : t)));
    selectedTender.setData((prev) => (prev && prev.id === id ? { ...prev, requirementSetStatus: status } : prev!));
  };

  const update = async (r: Requirement, change: RequirementUpdate, message: string) => {
    setBusy(r.id);
    try {
      const updated = await adminService.updateRequirement(r.id, change);
      requirements.setData((prev) => (prev ?? []).map((x) => (x.id === r.id ? updated : x)));
      if (selectedTender.data?.requirementSetStatus === "complete") setTenderStatus(r.tenderId, "pending_review");
      toast({ tone: "success", title: message });
    } catch (err) {
      toast({ tone: "error", title: "Could not update requirement", description: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const complete = async () => {
    setCompleting(true);
    try {
      const t = await adminService.completeRequirementSet(selectedId);
      setTenderStatus(t.id, "complete");
      setFilter("complete");
      toast({ tone: "success", title: "Requirement set marked complete", description: "Companies can now run eligibility checks for this tender." });
    } catch (err) {
      toast({ tone: "error", title: "Cannot complete review", description: errorMessage(err) });
    } finally {
      setCompleting(false);
    }
  };

  const items = (queue.data ?? []).filter((t) => t.requirementSetStatus === filter);
  const count = (s: QueueFilter) => (queue.data ?? []).filter((t) => t.requirementSetStatus === s).length;
  const reqs = requirements.data ?? [];
  const proposed = reqs.filter((r) => r.reviewStatus === "proposed").length;
  const t = selectedTender.data;

  return (
    <>
      <PageHeader title="Requirement Extraction Review" description="Approve, edit or reject the requirements proposed from each tender PDF. Only reviewed requirements are used for matching." />
      <ReviewRequestsCard />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,360px)_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Review queue</CardTitle>
            <CardDescription>Tenders with an uploaded PDF</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Tabs
              ariaLabel="Queue filter"
              value={filter}
              onChange={setFilter}
              className="w-full"
              items={[
                { value: "pending_review", label: "Pending", count: count("pending_review") },
                { value: "extracting", label: "Extracting", count: count("extracting") },
                { value: "complete", label: "Complete", count: count("complete") },
              ]}
            />
            {queue.error ? (
              <ErrorState message={queue.error} onRetry={queue.reload} />
            ) : queue.loading ? (
              <LoadingRows rows={3} />
            ) : items.length === 0 ? (
              <EmptyState icon={ClipboardCheck} title="Nothing here" description={filter === "pending_review" ? "No requirement sets are waiting for review." : undefined} className="py-8" />
            ) : (
              <ul className="space-y-2">
                {items.map((q) => (
                  <li key={q.id}>
                    <button
                      type="button"
                      onClick={() => select(q.id)}
                      className={cn(
                        "w-full rounded-lg border px-3 py-2.5 text-left transition-colors",
                        q.id === selectedId ? "border-primary bg-emerald-50/60" : "hover:border-sage-300 hover:bg-sage-25",
                      )}
                      aria-current={q.id === selectedId}
                    >
                      <p className="line-clamp-2 text-[13px] font-medium leading-snug">{q.title}</p>
                      <p className="mt-1 text-xs text-muted-foreground">
                        e-GP {q.egpTenderId} · {primaryDomain(q)}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          {!selectedId ? (
            <CardContent className="pt-5">
              <EmptyState icon={FileSearch} title="Select a tender" description="Choose a tender from the review queue to see its proposed requirements." />
            </CardContent>
          ) : selectedTender.loading || !t ? (
            <CardContent className="pt-5">{selectedTender.error ? <ErrorState message={selectedTender.error} /> : <LoadingRows rows={5} />}</CardContent>
          ) : (
            <>
              <CardHeader className="gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="info">{primaryDomain(t)}</Badge>
                  <RequirementSetBadge status={t.requirementSetStatus} />
                  <span className="text-xs text-muted-foreground">e-GP {t.egpTenderId}</span>
                </div>
                <CardTitle className="leading-snug">{t.title}</CardTitle>
                <CardDescription>{t.organization}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                {t.requirementSetStatus === "no_document" ? (
                  <EmptyState
                    icon={FileUp}
                    title="No tender PDF uploaded"
                    description="Upload the tender document to get proposed requirements."
                    action={<ButtonLink to={paths.admin.pdfUploadFor(t.id)} size="sm">Upload PDF</ButtonLink>}
                  />
                ) : t.requirementSetStatus === "extracting" && reqs.length === 0 ? (
                  <Alert variant="info">
                    <FileSearch aria-hidden />
                    <p>Text extraction is still running for this tender. Proposed requirements appear here when it finishes.</p>
                  </Alert>
                ) : requirements.loading ? (
                  <LoadingRows rows={4} />
                ) : requirements.error ? (
                  <ErrorState message={requirements.error} onRetry={requirements.reload} />
                ) : (
                  <>
                    <div className="flex flex-col gap-3 rounded-lg border bg-sage-25 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
                      <p className="text-[13px]">
                        <span className="font-semibold">{reqs.length - proposed}</span> of {reqs.length} reviewed
                        {proposed > 0 && <span className="text-muted-foreground"> · {proposed} still proposed</span>}
                      </p>
                      <Button onClick={complete} loading={completing} disabled={proposed > 0 || reqs.length === 0 || t.requirementSetStatus === "complete"}>
                        {!completing && <ShieldCheck />}
                        {t.requirementSetStatus === "complete" ? "Set is complete" : "Mark requirement set complete"}
                      </Button>
                    </div>
                    <ul className="space-y-3">
                      {reqs.map((r) => (
                        <li key={r.id} className={cn("rounded-xl border p-4", r.reviewStatus === "rejected" && "bg-sage-25 opacity-70")}>
                          <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                            <div className="min-w-0 flex-1">
                              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                                <ReviewStatusBadge status={r.reviewStatus} />
                                <Badge variant="outline">{REQUIREMENT_TYPE_LABELS[r.reqType]}</Badge>
                                <Badge variant={r.mandatory ? "dark" : "neutral"}>{r.mandatory ? "Mandatory" : "Optional"}</Badge>
                              </div>
                              <p className={cn("text-[14px] font-medium", r.reviewStatus === "rejected" && "line-through")}>{r.label}</p>
                              {r.valueNum !== null && (
                                <p className="text-xs text-muted-foreground">Value: {MONEY_TYPES.has(r.reqType) ? formatBdt(r.valueNum) : `${r.valueNum} years`}</p>
                              )}
                              <blockquote className="mt-2 border-l-2 border-softblue-300 pl-3 text-[12.5px] italic text-muted-foreground">
                                “{r.sourceText}” <span className="not-italic">— page {r.sourcePage}</span>
                              </blockquote>
                            </div>
                            <div className="flex shrink-0 gap-1.5">
                              <Button size="sm" variant={r.reviewStatus === "approved" ? "secondary" : "outline"} disabled={busy === r.id || r.reviewStatus === "approved"} onClick={() => update(r, { reviewStatus: "approved" }, "Requirement approved")}>
                                <Check /> Approve
                              </Button>
                              <Button size="sm" variant="outline" disabled={busy === r.id} onClick={() => setEditing(r)}>
                                <Pencil /> Edit
                              </Button>
                              <Button size="sm" variant="outline" disabled={busy === r.id || r.reviewStatus === "rejected"} onClick={() => update(r, { reviewStatus: "rejected" }, "Requirement rejected")} className="text-red-700 hover:bg-red-50">
                                <X /> Reject
                              </Button>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                    <DemoNotice>These are illustrative demo requirements, not text extracted from the real tender PDF.</DemoNotice>
                  </>
                )}
              </CardContent>
            </>
          )}
        </Card>
      </div>

      {editing && (
        <EditRequirementDialog key={editing.id} requirement={editing} onClose={() => setEditing(null)} onSave={(r, change) => update(r, change, "Requirement edited and approved").then(() => setEditing(null))} />
      )}
    </>
  );
}

function EditRequirementDialog({ requirement, onClose, onSave }: { requirement: Requirement; onClose: () => void; onSave: (r: Requirement, change: RequirementUpdate) => Promise<void> }) {
  const [label, setLabel] = useState(requirement.label);
  const [value, setValue] = useState(requirement.valueNum?.toString() ?? "");
  const [mandatory, setMandatory] = useState(requirement.mandatory);
  const [errors, setErrors] = useState<{ label?: string; value?: string }>({});
  const [saving, setSaving] = useState(false);

  const hasValue = requirement.valueNum !== null;
  const save = async () => {
    const n = Number(value.replace(/,/g, ""));
    const next = { label: required(label, "Requirement text"), value: hasValue && (!value.trim() || !Number.isFinite(n) || n < 0) ? "Enter a valid number." : undefined };
    setErrors(next);
    if (next.label || next.value) return;
    setSaving(true);
    try {
      await onSave(requirement, { label: label.trim(), valueNum: hasValue ? n : null, mandatory, reviewStatus: "edited" });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title="Edit requirement"
      description={`${REQUIREMENT_TYPE_LABELS[requirement.reqType]} · page ${requirement.sourcePage}`}
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button onClick={save} loading={saving}>
            Save and approve
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <blockquote className="border-l-2 border-softblue-300 pl-3 text-[12.5px] italic text-muted-foreground">“{requirement.sourceText}”</blockquote>
        <FormField label="Requirement text" error={errors.label} required>
          <Input value={label} onChange={(e) => setLabel(e.target.value)} />
        </FormField>
        {hasValue && (
          <FormField label={MONEY_TYPES.has(requirement.reqType) ? "Threshold (BDT)" : "Minimum years"} error={errors.value} required>
            <Input inputMode="numeric" value={value} onChange={(e) => setValue(e.target.value)} />
          </FormField>
        )}
        <label className="flex items-center gap-2.5 text-[13px]">
          <Checkbox checked={mandatory} onChange={(e) => setMandatory(e.target.checked)} />
          Mandatory requirement (a failure makes the result “Not Eligible”)
        </label>
      </div>
    </Dialog>
  );
}
