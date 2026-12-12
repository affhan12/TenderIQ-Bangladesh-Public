import { BarChart3, Info } from "lucide-react";
import { useState } from "react";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAsync } from "@/hooks/useAsync";
import { awardService } from "@/services";
import type { DomainMarket } from "@/types/award";
import { CompanyAwardDialog, CompanyLink } from "./CompanyAwardDialog";
import { awardDataSpan, formatLakhCrore } from "./format";

/** Market insights for the company's business domains (or every domain), from past e-GP contract awards. */
export function MarketInsights({ domains }: { domains?: string[] }) {
  const key = (domains ?? []).join("|");
  const { data, error, loading, reload } = useAsync(() => awardService.market(domains), [key]);
  const [company, setCompany] = useState<{ key: string; name: string } | null>(null);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <BarChart3 className="size-4 text-primary" aria-hidden /> Market insights
        </CardTitle>
        <CardDescription>Who wins contracts in your domains, at what value and by which method</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? (
          <ErrorState message={error} onRetry={reload} />
        ) : loading || !data ? (
          <LoadingRows rows={3} />
        ) : data.data.totalAwards === 0 ? (
          <EmptyState icon={BarChart3} title="No award data yet" description="Market insights appear after the e-GP contract award list is imported." />
        ) : data.domains.length === 0 ? (
          <EmptyState icon={BarChart3} title="No business domains" description="Add business domains to your company profile to see their market." />
        ) : (
          <>
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Domain</TableHead>
                    <TableHead className="text-right">Contracts</TableHead>
                    <TableHead className="text-right">Companies</TableHead>
                    <TableHead className="text-right">Typical value</TableHead>
                    <TableHead>Most wins</TableHead>
                    <TableHead>Usual method</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.domains.map((d) => (
                    <DomainRow key={d.domain} d={d} onCompany={(k, n) => setCompany({ key: k, name: n })} />
                  ))}
                </TableBody>
              </Table>
            </div>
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

function DomainRow({ d, onCompany }: { d: DomainMarket; onCompany: (key: string, name: string) => void }) {
  if (d.contracts === 0) {
    return (
      <TableRow>
        <TableCell className="font-medium">{d.domain}</TableCell>
        <TableCell colSpan={5} className="text-muted-foreground">
          No contracts in the award data yet
        </TableCell>
      </TableRow>
    );
  }
  const concentration = d.top5Share < 0.25 ? "open market" : "concentrated";
  return (
    <TableRow>
      <TableCell className="font-medium">{d.domain}</TableCell>
      <TableCell className="text-right tabular-nums">{d.contracts}</TableCell>
      <TableCell className="text-right tabular-nums">{d.companies}</TableCell>
      <TableCell className="text-right tabular-nums">
        {d.typicalValue ? formatLakhCrore(d.typicalValue.median) : "—"}
      </TableCell>
      <TableCell>
        <p className="text-[13px]">
          {d.topWinners.slice(0, 3).map((w, i) => (
            <span key={w.winnerKey}>
              {i > 0 && ", "}
              <CompanyLink name={w.name} onClick={() => onCompany(w.winnerKey, w.name)} /> ({w.contracts})
            </span>
          ))}
        </p>
        <p className="text-xs text-muted-foreground">
          Top 5 won {Math.round(d.top5Share * 100)}% · {concentration}
        </p>
      </TableCell>
      <TableCell>{d.methods[0] ? `${d.methods[0].method} (${d.methods[0].contracts})` : "—"}</TableCell>
    </TableRow>
  );
}
