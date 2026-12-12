import { Award as AwardIcon, Info, Trophy } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { formatDate } from "@/lib/format";
import { awardService } from "@/services";
import { CompanyAwardDialog, CompanyLink } from "./CompanyAwardDialog";
import { awardDataSpan, formatLakhCrore } from "./format";

/** "Who usually wins": this tender's own award (if signed) and similar past e-GP contracts. */
export function WhoUsuallyWins({ tenderId }: { tenderId: string }) {
  const { data, error, loading, reload } = useAsync(() => awardService.tenderInsights(tenderId), [tenderId]);
  const [company, setCompany] = useState<{ key: string; name: string } | null>(null);
  const open = (key: string, name: string) => setCompany({ key, name });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="size-4 text-primary" aria-hidden /> Who usually wins
        </CardTitle>
        <CardDescription>Similar contracts awarded through e-GP, with winners and values</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {error ? (
          <ErrorState message={error} onRetry={reload} />
        ) : loading || !data ? (
          <LoadingRows rows={3} />
        ) : data.data.totalAwards === 0 ? (
          <EmptyState icon={AwardIcon} title="No award data yet" description="An administrator imports the e-GP contract award list with `python -m app.cli import-awards`." />
        ) : (
          <>
            {data.ownAwards.length > 0 && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 px-3 py-2.5 text-[13px]">
                <p className="font-medium text-emerald-900">This tender has been awarded</p>
                {data.ownAwards.map((a) => (
                  <p key={a.id} className="mt-0.5 text-emerald-900">
                    <CompanyLink name={a.awardedTo} onClick={() => open(a.winnerKey, a.awardedTo)} /> · {formatLakhCrore(a.valueBdt)}
                    {a.signingDate ? ` · contract signed ${formatDate(a.signingDate)}` : ""}
                  </p>
                ))}
              </div>
            )}

            {data.similarAwards.length === 0 ? (
              <p className="text-[13px] text-muted-foreground">No similar past contracts were found in the award data.</p>
            ) : (
              <>
                <div className="grid gap-3 sm:grid-cols-3">
                  <Fact label="Typical contract value" value={data.typicalValue ? formatLakhCrore(data.typicalValue.median) : "—"} hint={data.typicalValue ? `Middle half: ${formatLakhCrore(data.typicalValue.p25)} – ${formatLakhCrore(data.typicalValue.p75)}` : undefined} />
                  <Fact label="Similar contracts" value={String(data.similarAwards.length)} hint="Closest titles in the award list" />
                  <Fact label="Usual method" value={data.methods[0]?.method ?? "—"} hint={data.methods.map((m) => `${m.method} (${m.contracts})`).join(", ") || undefined} />
                </div>

                {data.frequentWinners.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs font-medium text-muted-foreground">Winners of these contracts — select a company for its details</p>
                    <div className="flex flex-wrap gap-1.5">
                      {data.frequentWinners.map((w) => (
                        <button key={w.winnerKey} type="button" onClick={() => open(w.winnerKey, w.name)} className="rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                          <Badge variant={w.contracts > 1 ? "info" : "neutral"} className="cursor-pointer hover:border-primary hover:text-primary">
                            {w.name} · {w.contracts}
                          </Badge>
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <ul className="divide-y rounded-lg border">
                  {data.similarAwards.map((a) => (
                    <li key={a.id} className="flex flex-col gap-1 px-3 py-2.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                      <div className="min-w-0">
                        <p className="line-clamp-2 text-[13px] font-medium">{a.title}</p>
                        <p className="truncate text-xs text-muted-foreground">
                          {a.procuringEntity}
                          {a.district ? ` · ${a.district}` : ""} · e-GP {a.egpTenderId}
                        </p>
                      </div>
                      <div className="shrink-0 text-left sm:text-right">
                        <CompanyLink name={a.awardedTo} onClick={() => open(a.winnerKey, a.awardedTo)} className="text-[13px] font-medium" />
                        <p className="text-xs text-muted-foreground">
                          {formatLakhCrore(a.valueBdt)} · {a.procurementMethod || "—"}
                          {a.signingDate ? ` · ${formatDate(a.signingDate)}` : ""}
                        </p>
                      </div>
                    </li>
                  ))}
                </ul>
              </>
            )}

            <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
              <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
              <span>
                {data.note} Source: {awardDataSpan(data.data)}.
              </span>
            </p>
          </>
        )}
      </CardContent>
      <CompanyAwardDialog winnerKey={company?.key ?? null} name={company?.name} onClose={() => setCompany(null)} />
    </Card>
  );
}

function Fact({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border bg-sage-25 px-3 py-2.5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-0.5 text-[15px] font-semibold tabular-nums">{value}</p>
      {hint && <p className="mt-0.5 text-[11.5px] leading-snug text-muted-foreground">{hint}</p>}
    </div>
  );
}
