import { AlertTriangle, CalendarPlus, CheckCircle2, ClipboardList, Circle, XCircle } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ErrorState, LoadingRows } from "@/components/common/States";
import { EgpTenderLink } from "@/components/tender/EgpTenderLink";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Progress } from "@/components/ui/progress";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { timeLeft } from "@/lib/format";
import { downloadIcs, tenderEvent } from "@/lib/ics";
import { cn } from "@/lib/utils";
import { paths } from "@/routes/paths";
import { trackingService } from "@/services";
import { errorMessage } from "@/services/http";
import type { BidChecklist as Checklist, ChecklistItem } from "@/types/tracking";

const FIX_LINKS: Record<NonNullable<ChecklistItem["fix"]>, { to: string; label: string } | null> = {
  profile: { to: paths.company.profile, label: "Complete profile" },
  documents: { to: paths.company.documents, label: "Upload documents" },
  eligibility: null, // the eligibility card is on the same page
};

/** Bid preparation checklist. TenderIQ does not submit bids; the last step happens on e-GP. */
export function BidChecklistCard({ tenderId, egpTenderId, refreshKey, onTrackingChange }: { tenderId: string; egpTenderId: string; refreshKey?: unknown; onTrackingChange?: () => void }) {
  const { toast } = useToast();
  const list = useAsync(() => trackingService.getChecklist(tenderId), [tenderId, refreshKey]);
  const [busy, setBusy] = useState<string | null>(null);

  const toggle = async (c: Checklist, key: string) => {
    const done = c.items.filter((i) => !i.auto && (i.key === key ? !i.done : i.done)).map((i) => i.key);
    setBusy(key);
    try {
      const next = await trackingService.updateChecklist(tenderId, done);
      list.setData(next);
      if (next.trackingStatus !== c.trackingStatus) onTrackingChange?.();
    } catch (err) {
      toast({ tone: "error", title: "Could not save the checklist", description: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const c = list.data;
  const closed = c ? c.hoursLeft < 0 : false;
  const urgent = c ? c.hoursLeft >= 0 && c.hoursLeft <= 72 : false;

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ClipboardList className="size-4 text-primary" aria-hidden /> Bid preparation
        </CardTitle>
        <CardDescription>TenderIQ does not submit bids. Prepare here, then submit on e-GP.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {list.error ? (
          <ErrorState message={list.error} onRetry={list.reload} />
        ) : !c ? (
          <LoadingRows rows={4} />
        ) : (
          <>
            <div
              className={cn(
                "flex items-center gap-2 rounded-lg border px-3 py-2 text-[13px]",
                closed ? "bg-sage-25 text-muted-foreground" : urgent ? "border-amber-200 bg-amber-50 font-medium text-amber-800" : "bg-sage-25",
              )}
            >
              {urgent && <AlertTriangle className="size-4 shrink-0" aria-hidden />}
              <span className="flex-1">{closed ? "This tender has closed." : `${timeLeft(c.hoursLeft)} to submit on e-GP`}</span>
              {!closed && (
                <button
                  type="button"
                  onClick={() => downloadIcs([tenderEvent({ ...c.tender, id: tenderId })], `tender-${c.tender.egpTenderId}.ics`)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                  title="Download a calendar event with a reminder one day before"
                >
                  <CalendarPlus className="size-3.5" aria-hidden /> Add to calendar
                </button>
              )}
            </div>
            <div>
              <div className="mb-1.5 flex justify-between text-xs text-muted-foreground">
                <span>Progress</span>
                <span>
                  {c.done} of {c.total}
                </span>
              </div>
              <Progress value={(c.done / c.total) * 100} label="Bid preparation progress" />
            </div>

            <ul className="space-y-2.5">
              {c.items.map((i) => (
                <li key={i.key} className="flex items-start gap-2.5 text-[13px]">
                  {i.auto ? (
                    i.done ? (
                      <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-primary" aria-label="Done" />
                    ) : (
                      <XCircle className="mt-0.5 size-4 shrink-0 text-amber-600" aria-label="Not done" />
                    )
                  ) : (
                    <Checkbox
                      className="mt-0.5"
                      checked={i.done}
                      disabled={busy !== null || closed}
                      onChange={() => toggle(c, i.key)}
                      aria-label={i.label}
                    />
                  )}
                  <div className="min-w-0">
                    <p className={cn("leading-snug", i.done && !i.auto && "text-muted-foreground line-through")}>{i.label}</p>
                    {i.detail && <p className="mt-0.5 text-xs text-muted-foreground">{i.detail}</p>}
                    {!i.done && i.hint && <p className="mt-0.5 text-xs text-muted-foreground">{i.hint}</p>}
                    {!i.done && i.fix && FIX_LINKS[i.fix] && (
                      <Link to={FIX_LINKS[i.fix]!.to} className="mt-0.5 inline-block text-xs font-medium text-primary hover:underline">
                        {FIX_LINKS[i.fix]!.label}
                      </Link>
                    )}
                  </div>
                </li>
              ))}
            </ul>
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Circle className="size-2.5 fill-current" aria-hidden /> Ticks are saved for your company only. Ticking a step tracks the tender as "Preparing bid".
            </p>
          </>
        )}
        <EgpTenderLink egpTenderId={egpTenderId} className="border-t pt-3" />
      </CardContent>
    </Card>
  );
}
