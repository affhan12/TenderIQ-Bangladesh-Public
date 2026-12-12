import { Check, FileUp, Loader2, Send, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { formatLakhCrore } from "@/components/award/format";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { cn } from "@/lib/utils";
import { matchService } from "@/services";
import { errorMessage } from "@/services/http";
import type { SelfReviewDecision, SelfReviewItem } from "@/types/match";
import { REQUIREMENT_TYPE_LABELS } from "@/types/requirement";

type Draft = Record<string, { decision: "approved" | "rejected" | null; value: string }>;

function shownValue(i: SelfReviewItem): string | null {
  if (i.valueNum === null) return null;
  return i.reqType === "experience_years" ? `${i.valueNum} years` : formatLakhCrore(i.valueNum);
}

/**
 * When the administrator has not reviewed a tender yet: the company uploads the notice PDF, reviews the
 * extracted requirements for its own check ("self-reviewed"), or asks the administrator for a review.
 */
export function SelfReviewPanel({ tenderId, onReady }: { tenderId: string; onReady: () => void }) {
  const { toast } = useToast();
  const review = useAsync(() => matchService.getSelfReview(tenderId), [tenderId]);
  const [draft, setDraft] = useState<Draft>({});
  const [busy, setBusy] = useState<"upload" | "save" | "request" | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const r = review.data;
  const reading = r?.documentStatus === "uploaded" || r?.documentStatus === "extracting";

  // poll while the worker reads the PDF
  useEffect(() => {
    if (!reading) return;
    const t = window.setInterval(review.reload, 3000);
    return () => window.clearInterval(t);
  }, [reading, review.reload]);

  // start the draft from saved decisions
  useEffect(() => {
    if (!r) return;
    setDraft(Object.fromEntries(r.items.map((i) => [i.requirementId, { decision: i.decision, value: i.companyValue?.toString() ?? "" }])));
  }, [r]);

  const upload = async (file: File | undefined) => {
    if (!file) return;
    setBusy("upload");
    try {
      await matchService.uploadTenderPdf(tenderId, file);
      toast({ tone: "success", title: "PDF uploaded", description: "Reading the requirements… this takes a few seconds." });
      review.reload();
    } catch (err) {
      toast({ tone: "error", title: "Upload failed", description: errorMessage(err) });
    } finally {
      setBusy(null);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const request = async () => {
    setBusy("request");
    try {
      review.setData(await matchService.requestReview(tenderId));
      toast({ tone: "success", title: "Review requested", description: "The administrator sees your request in Requirement Review." });
    } catch (err) {
      toast({ tone: "error", title: "Could not send the request", description: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const save = async () => {
    if (!r) return;
    const items: SelfReviewDecision[] = r.items
      .filter((i) => draft[i.requirementId]?.decision)
      .map((i) => {
        const d = draft[i.requirementId]!;
        const v = d.value.trim() === "" ? null : Number(d.value.replace(/,/g, ""));
        return { requirementId: i.requirementId, decision: d.decision!, valueNum: Number.isFinite(v) ? v : null };
      });
    setBusy("save");
    try {
      const next = await matchService.saveSelfReview(tenderId, items);
      review.setData(next);
      if (next.ready) onReady();
      else toast({ tone: "info", title: "Saved", description: "Decide every requirement (approve at least one) to run the check." });
    } catch (err) {
      toast({ tone: "error", title: "Could not save", description: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const set = (id: string, patch: Partial<Draft[string]>) => setDraft((d) => ({ ...d, [id]: { ...(d[id] ?? { decision: null, value: "" }), ...patch } }));
  const decided = r ? r.items.filter((i) => draft[i.requirementId]?.decision).length : 0;

  const fileInput = (
    <input ref={fileRef} type="file" accept="application/pdf,.pdf" className="hidden" onChange={(e) => upload(e.target.files?.[0])} aria-label="Tender notice PDF" />
  );
  const requestButton = r?.requested ? (
    <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <Check className="size-3.5 text-primary" aria-hidden /> Review requested from the administrator
    </p>
  ) : (
    <Button variant="ghost" size="sm" onClick={request} loading={busy === "request"} className="px-0 text-primary">
      {busy !== "request" && <Send />} Ask the administrator to review
    </Button>
  );

  if (review.error) return <Alert variant="danger">{review.error}</Alert>;
  if (!r) return <p className="text-xs text-muted-foreground">Loading…</p>;

  if (reading)
    return (
      <div className="flex items-center gap-2 rounded-lg border bg-sage-25 px-3 py-2 text-[13px]">
        <Loader2 className="size-4 animate-spin text-primary" aria-hidden /> Reading the tender PDF… (the PDF worker must be running)
      </div>
    );

  if (!r.items.length)
    return (
      <div className="space-y-3 text-[13px]">
        {r.documentStatus === "failed" && <Alert variant="danger">The PDF could not be read{r.documentError ? `: ${r.documentError}` : "."} Try another copy.</Alert>}
        {r.documentStatus === "extracted" && <Alert variant="warning">No requirements were found in this PDF. Ask the administrator to review it.</Alert>}
        <p className="text-muted-foreground">Have the tender notice PDF from e-GP? Upload it and review the requirements yourself to check now.</p>
        {fileInput}
        <Button className="w-full" variant="outline" onClick={() => fileRef.current?.click()} loading={busy === "upload"}>
          {busy !== "upload" && <FileUp />} Upload tender PDF
        </Button>
        {requestButton}
      </div>
    );

  return (
    <div className="space-y-3 text-[13px]">
      <p className="text-muted-foreground">
        Requirements found in the PDF. Approve the ones that are correct, reject the rest. Your decisions are used only for your company; the administrator also reviews this tender.
      </p>
      <ul className="space-y-2.5">
        {r.items.map((i) => {
          const d = draft[i.requirementId];
          return (
            <li key={i.requirementId} className="rounded-lg border p-2.5">
              <p className="text-xs text-muted-foreground">
                {REQUIREMENT_TYPE_LABELS[i.reqType]}
                {i.sourcePage ? ` · page ${i.sourcePage}` : ""}
                {i.mandatory ? "" : " · optional"}
              </p>
              <p className="mt-0.5 leading-snug">{i.label}</p>
              {shownValue(i) && <p className="mt-0.5 text-xs font-medium">{shownValue(i)}</p>}
              {i.needsValue && (
                <Input
                  className="mt-1.5 h-8 text-[13px]"
                  inputMode="decimal"
                  placeholder={i.reqType === "experience_years" ? "Years from the PDF" : "Amount in BDT from the PDF"}
                  value={d?.value ?? ""}
                  onChange={(e) => set(i.requirementId, { value: e.target.value })}
                  aria-label={`Value for ${i.label}`}
                />
              )}
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  onClick={() => set(i.requirementId, { decision: "approved" })}
                  aria-pressed={d?.decision === "approved"}
                  className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs", d?.decision === "approved" ? "border-primary bg-primary text-primary-foreground" : "hover:bg-sage-50")}
                >
                  <Check className="size-3.5" aria-hidden /> Correct
                </button>
                <button
                  type="button"
                  onClick={() => set(i.requirementId, { decision: "rejected" })}
                  aria-pressed={d?.decision === "rejected"}
                  className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs", d?.decision === "rejected" ? "border-destructive bg-destructive text-destructive-foreground" : "hover:bg-sage-50")}
                >
                  <X className="size-3.5" aria-hidden /> Wrong
                </button>
              </div>
            </li>
          );
        })}
      </ul>
      <Button className="w-full" onClick={save} loading={busy === "save"} disabled={decided === 0}>
        Save &amp; check eligibility ({decided}/{r.items.length})
      </Button>
      {requestButton}
    </div>
  );
}
