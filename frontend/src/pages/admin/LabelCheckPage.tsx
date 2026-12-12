import { CheckCheck, ScanSearch, SkipForward } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { cn } from "@/lib/utils";
import { adminService } from "@/services";
import { errorMessage } from "@/services/http";
import type { LabelAuditSource } from "@/types/engagement";
import { DOMAINS } from "@/types/tender";

const SOURCE_LABELS: Record<string, string> = {
  rule: "Keyword rule (scraped tenders)",
  portal: "e-GP collection label",
  none: "No label",
  admin: "Administrator",
  all: "All checked",
};

const pct = (v: number | null) => (v === null ? "—" : `${Math.round(v * 100)}%`);

export default function LabelCheckPage() {
  const { toast } = useToast();
  const [source, setSource] = useState<LabelAuditSource>("rule");
  const summary = useAsync(() => adminService.labelAuditSummary(), []);
  const queue = useAsync(() => adminService.labelAuditNext(source, 10), [source]);
  const [picked, setPicked] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  const current = queue.data?.[0];
  const next = () => {
    setPicked([]);
    queue.setData((q) => (q ?? []).slice(1));
  };
  const save = async (domains: string[]) => {
    if (!current) return;
    setSaving(true);
    try {
      await adminService.labelAuditSubmit(current.tenderId, domains);
      summary.reload();
      if ((queue.data?.length ?? 0) <= 1) queue.reload();
      next();
    } catch (err) {
      toast({ tone: "error", title: "Could not save", description: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Label Accuracy Check"
        description="Label random tenders yourself, without seeing the system's domains. TenderIQ compares your answers with its labels to measure real accuracy on new data."
      />

      <div className="grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader className="flex-row items-start justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2">
                <ScanSearch className="size-4 text-primary" aria-hidden /> Blind check
              </CardTitle>
              <CardDescription>Pick every domain that fits the title. Choose “None fits” if no domain does.</CardDescription>
            </div>
            <Select value={source} onChange={(e) => setSource(e.target.value as LabelAuditSource)} aria-label="Which tenders to check" className="w-56 shrink-0">
              <option value="rule">Scraped tenders (keyword rule)</option>
              <option value="portal">Collected tenders (e-GP label)</option>
              <option value="any">Any tender</option>
            </Select>
          </CardHeader>
          <CardContent>
            {queue.error ? (
              <ErrorState message={queue.error} onRetry={queue.reload} />
            ) : queue.loading && !queue.data ? (
              <LoadingRows rows={4} />
            ) : !current ? (
              <EmptyState icon={CheckCheck} title="Nothing left to check here" description="Every tender of this kind has been checked, or none exists." />
            ) : (
              <div className="space-y-4">
                <div className="rounded-lg border bg-sage-25 p-4">
                  <p className="text-xs text-muted-foreground">
                    e-GP {current.egpTenderId} · {current.portalCategory || "no portal category"}
                  </p>
                  <p className="mt-1 text-[14px] font-medium leading-relaxed">{current.title}</p>
                  <p className="mt-1 text-[13px] text-muted-foreground">{current.organization}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {DOMAINS.map((d) => {
                    const on = picked.includes(d);
                    return (
                      <button
                        key={d}
                        type="button"
                        aria-pressed={on}
                        onClick={() => setPicked((p) => (on ? p.filter((x) => x !== d) : [...p, d]))}
                        className={cn(
                          "rounded-full border px-3 py-1 text-[12.5px] transition-colors",
                          on ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-sage-50",
                        )}
                      >
                        {d}
                      </button>
                    );
                  })}
                </div>
                <div className="flex flex-wrap items-center gap-2 border-t pt-4">
                  <Button onClick={() => save(picked)} loading={saving} disabled={!picked.length}>
                    Save &amp; next
                  </Button>
                  <Button variant="outline" onClick={() => save([])} disabled={saving}>
                    None fits
                  </Button>
                  <Button variant="ghost" onClick={next} disabled={saving}>
                    <SkipForward /> Skip
                  </Button>
                  <span className="ml-auto text-xs text-muted-foreground">{queue.data?.length ?? 0} in this batch</span>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>Results so far</CardTitle>
            <CardDescription>{summary.data ? `${summary.data.audited} tender(s) checked` : "Loading…"}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-[13px]">
            {summary.error ? (
              <ErrorState message={summary.error} onRetry={summary.reload} />
            ) : !summary.data ? (
              <LoadingRows rows={3} />
            ) : summary.data.audited === 0 ? (
              <p className="text-muted-foreground">No checks yet. Label a few tenders on the left; about 100 per source gives a usable estimate.</p>
            ) : (
              <>
                <table className="w-full text-left">
                  <thead className="text-xs text-muted-foreground">
                    <tr>
                      <th className="py-1.5 font-medium">Label source</th>
                      <th className="py-1.5 text-right font-medium">Checked</th>
                      <th className="py-1.5 text-right font-medium">Exact</th>
                      <th className="py-1.5 text-right font-medium">Overlap</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {summary.data.bySource.map((s) => (
                      <tr key={s.source} className={s.source === "all" ? "font-medium" : undefined}>
                        <td className="py-1.5">{SOURCE_LABELS[s.source] ?? s.source}</td>
                        <td className="py-1.5 text-right">{s.audited}</td>
                        <td className="py-1.5 text-right">{pct(s.exactRate)}</td>
                        <td className="py-1.5 text-right">{pct(s.overlapRate)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {summary.data.noneFits > 0 && <p className="text-xs text-muted-foreground">“None fits” answers: {summary.data.noneFits}</p>}
                {summary.data.byDomain.length > 0 && (
                  <details>
                    <summary className="cursor-pointer text-xs font-medium text-primary">Per domain (precision / recall)</summary>
                    <ul className="mt-2 space-y-1">
                      {summary.data.byDomain.map((d) => (
                        <li key={d.domain} className="flex items-center justify-between gap-2">
                          <span className="truncate">{d.domain}</span>
                          <span className="flex shrink-0 gap-1.5">
                            <Badge variant="neutral" title={`System gave this domain ${d.systemCount} time(s)`}>
                              P {pct(d.precision)}
                            </Badge>
                            <Badge variant="neutral" title={`You gave this domain ${d.adminCount} time(s)`}>
                              R {pct(d.recall)}
                            </Badge>
                          </span>
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
                <p className="text-xs leading-relaxed text-muted-foreground">{summary.data.note}</p>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
