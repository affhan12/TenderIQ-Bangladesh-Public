import { BellRing, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast";
import { relativeTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { companyService } from "@/services";
import { errorMessage } from "@/services/http";
import type { NewTenders, Recommendation } from "@/types/engagement";

/** "N new tenders in your domains since …" with a button that marks them as seen. */
export function NewTendersCard({ data, onSeen }: { data: NewTenders; onSeen: () => void }) {
  const { toast } = useToast();
  const [busy, setBusy] = useState(false);
  if (data.count === 0) return null;
  const seen = async () => {
    setBusy(true);
    try {
      await companyService.markNewTendersSeen();
      onSeen();
    } catch (err) {
      toast({ tone: "error", title: "Could not update", description: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="border-softblue-200 bg-softblue-50/60">
      <CardContent className="pt-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex min-w-0 items-start gap-3">
            <BellRing className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden />
            <div className="min-w-0">
              <p className="text-sm font-medium">
                {data.count} new open tender{data.count === 1 ? "" : "s"} in your domains
              </p>
              <p className="mt-0.5 text-[13px] text-muted-foreground">Added {relativeTime(data.since)} or later. Newest:</p>
              <ul className="mt-2 space-y-1">
                {data.items.map((t) => (
                  <li key={t.id} className="truncate text-[13px]">
                    <Link to={paths.company.tender(t.id)} className="font-medium hover:text-primary hover:underline">
                      {t.egpTenderId} · {t.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <Button variant="outline" size="sm" onClick={seen} loading={busy} className="shrink-0">
            Mark as seen
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

/** Ranked open tenders with the reasons behind each rank (a points scheme, not a prediction). */
export function RecommendedCard({ items }: { items: Recommendation[] }) {
  if (!items.length) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="size-4 text-primary" aria-hidden /> Recommended for you
        </CardTitle>
        <CardDescription>Ranked by your domains, eligibility results and time left. Reasons are shown; this does not predict who will win.</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="divide-y">
          {items.map((r, i) => (
            <li key={r.tender.id} className="flex gap-3 py-3 first:pt-0 last:pb-0">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-sage-100 text-xs font-semibold text-forest-800">{i + 1}</span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-col gap-1 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                  <Link to={paths.company.tender(r.tender.id)} className="line-clamp-1 text-[13.5px] font-medium hover:text-primary">
                    {r.tender.title}
                  </Link>
                  <div className="flex shrink-0 items-center gap-3">
                    <Badge variant="info">{primaryDomain(r.tender)}</Badge>
                    <ClosingIn closingAt={r.tender.closingAt} />
                  </div>
                </div>
                <p className="truncate text-xs text-muted-foreground">{r.tender.organization}</p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {r.reasons.map((x) => (
                    <span key={x} className="rounded-md bg-sage-50 px-1.5 py-0.5 text-[11.5px] text-sage-700 ring-1 ring-sage-200">
                      {x}
                    </span>
                  ))}
                </div>
              </div>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  );
}
