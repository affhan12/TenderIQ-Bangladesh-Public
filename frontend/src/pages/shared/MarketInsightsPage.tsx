import { BarChart3, Building2, Info, Search, Trophy, Wallet } from "lucide-react";
import { useEffect, useState } from "react";
import { HBarChart } from "@/components/charts/HBarChart";
import { CompanyAwardDialog, CompanyLink } from "@/components/award/CompanyAwardDialog";
import { MarketInsights } from "@/components/award/MarketInsights";
import { awardDataSpan, formatLakhCrore } from "@/components/award/format";
import { Pagination } from "@/components/common/Pagination";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { EmptyState, ErrorState, LoadingCards, LoadingRows } from "@/components/common/States";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAsync } from "@/hooks/useAsync";
import { formatDate } from "@/lib/format";
import { awardService } from "@/services";
import type { LabelCount } from "@/types/award";
import { DOMAINS } from "@/types/tender";

const ALL = "";
const PAGE_SIZE = 15;

/** Market Insights: who wins public contracts, at what value, from which buyers (e-GP award list). */
export default function MarketInsightsPage() {
  const [domain, setDomain] = useState(ALL);
  const [company, setCompany] = useState<{ key: string; name: string } | null>(null);
  const openCompany = (key: string, name: string) => setCompany({ key, name });
  const overview = useAsync(() => awardService.overview(domain || undefined), [domain]);
  const o = overview.data;

  return (
    <>
      <PageHeader
        title="Market Insights"
        description="Who wins public contracts in Bangladesh, at what value, by which method and from which buyers — from the e-GP contract award list."
        actions={
          <Select aria-label="Domain" value={domain} onChange={(e) => setDomain(e.target.value)} className="w-64">
            <option value={ALL}>All domains</option>
            {DOMAINS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
            <option value="Other">Other (outside the 10 domains)</option>
          </Select>
        }
      />

      {overview.error ? (
        <ErrorState message={overview.error} onRetry={overview.reload} />
      ) : overview.loading || !o ? (
        <div className="space-y-6">
          <LoadingCards />
          <LoadingRows rows={4} />
        </div>
      ) : o.data.totalAwards === 0 ? (
        <EmptyState icon={BarChart3} title="No award data yet" description="Market insights appear after an administrator imports the e-GP contract award list." />
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard label="Contracts awarded" value={o.contracts.toLocaleString("en-IN")} hint={o.domain ?? "All domains"} icon={Trophy} tone="green" />
            <StatCard label="Winning companies" value={o.companies.toLocaleString("en-IN")} hint="Distinct winners" icon={Building2} tone="blue" />
            <StatCard
              label="Typical contract value"
              value={o.typicalValue ? formatLakhCrore(o.typicalValue.median) : "—"}
              hint={o.typicalValue ? `Middle half ${formatLakhCrore(o.typicalValue.p25)} – ${formatLakhCrore(o.typicalValue.p75)}` : undefined}
              icon={Wallet}
              tone="amber"
            />
            <StatCard
              label="Top-5 winners' share"
              value={`${Math.round(o.top5Share * 100)}%`}
              hint={o.top5Share < 0.25 ? "Open market — no company dominates" : "Concentrated market"}
              icon={BarChart3}
              tone="sage"
            />
          </div>

          <div className="grid gap-6 xl:grid-cols-2">
            <ChartCard title="Contracts by value" description="How large the awarded contracts are" items={o.valueBands} />
            <ChartCard title="Procurement methods" description="RFQ and LTM are usually small contracts; OTM larger ones" items={o.methods.map((m) => ({ label: m.method, contracts: m.contracts }))} />
            {!o.domain && <ChartCard title="Contracts by domain" description="A contract can belong to more than one domain" items={o.domains} />}
            <ChartCard title="Biggest buyers (ministries)" description="Ministries that awarded the most contracts" items={o.ministries} />
            <ChartCard title="Districts" description="Where the contracts were awarded" items={o.districts} />
          </div>

          <WinnersCard domain={domain} onCompany={openCompany} />
          <AwardsCard domain={domain} onCompany={openCompany} />
          {!o.domain && <MarketInsights domains={[...DOMAINS]} />}

          <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            <span>
              {o.note} Source: {awardDataSpan(o.data)}. The list names only winners, so no win rates are shown.
            </span>
          </p>
        </div>
      )}
      <CompanyAwardDialog winnerKey={company?.key ?? null} name={company?.name} onClose={() => setCompany(null)} />
    </>
  );
}

function ChartCard({ title, description, items }: { title: string; description: string; items: LabelCount[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-[13px] text-muted-foreground">No data.</p>
        ) : (
          <HBarChart ariaLabel={title} data={items.map((i) => ({ label: i.label, value: i.contracts }))} />
        )}
      </CardContent>
    </Card>
  );
}

function useDebounced<T>(value: T, ms = 300): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(t);
  }, [value, ms]);
  return v;
}

function WinnersCard({ domain, onCompany }: { domain: string; onCompany: (key: string, name: string) => void }) {
  const [q, setQ] = useState("");
  const term = useDebounced(q);
  const { data, error, loading, reload } = useAsync(() => awardService.winners(term || undefined, domain || undefined, 15), [term, domain]);

  return (
    <Card>
      <CardHeader className="flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle className="flex items-center gap-2">
            <Trophy className="size-4 text-primary" aria-hidden /> Top winning companies
          </CardTitle>
          <CardDescription>Ranked by contracts won — select a company for its full record</CardDescription>
        </div>
        <SearchBox value={q} onChange={setQ} placeholder="Search a company" label="Search companies" />
      </CardHeader>
      <CardContent>
        {error ? (
          <ErrorState message={error} onRetry={reload} />
        ) : loading || !data ? (
          <LoadingRows rows={4} />
        ) : data.length === 0 ? (
          <p className="text-[13px] text-muted-foreground">No company matches “{term}”.</p>
        ) : (
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-10">#</TableHead>
                  <TableHead>Company</TableHead>
                  <TableHead className="text-right">Contracts</TableHead>
                  <TableHead className="text-right">Total value</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.map((w, i) => (
                  <TableRow key={w.winnerKey}>
                    <TableCell className="tabular-nums text-muted-foreground">{i + 1}</TableCell>
                    <TableCell>
                      <CompanyLink name={w.name} onClick={() => onCompany(w.winnerKey, w.name)} className="text-[13.5px] font-medium" />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{w.contracts}</TableCell>
                    <TableCell className="text-right tabular-nums">{formatLakhCrore(w.totalValueBdt)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function AwardsCard({ domain, onCompany }: { domain: string; onCompany: (key: string, name: string) => void }) {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const term = useDebounced(q);
  useEffect(() => setPage(1), [term, domain]);
  const { data, error, loading, reload } = useAsync(() => awardService.list({ q: term || undefined, domain: domain || undefined, page, pageSize: PAGE_SIZE }), [term, domain, page]);

  return (
    <Card>
      <CardHeader className="flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <CardTitle>Recent contract awards</CardTitle>
          <CardDescription>Search by title, company, procuring entity or e-GP tender ID</CardDescription>
        </div>
        <SearchBox value={q} onChange={setQ} placeholder="e.g. computer, laptop, road" label="Search awards" />
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? (
          <ErrorState message={error} onRetry={reload} />
        ) : loading || !data ? (
          <LoadingRows rows={5} />
        ) : data.items.length === 0 ? (
          <p className="text-[13px] text-muted-foreground">No contract award matches “{term}”.</p>
        ) : (
          <>
            <ul className="divide-y rounded-lg border">
              {data.items.map((a) => (
                <li key={a.id} className="flex flex-col gap-1 px-3 py-2.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
                  <div className="min-w-0">
                    <p className="line-clamp-2 text-[13px] font-medium">{a.title}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      {a.procuringEntity}
                      {a.district ? ` · ${a.district}` : ""} · e-GP {a.egpTenderId} · {a.domains.join(", ")}
                    </p>
                  </div>
                  <div className="shrink-0 text-left sm:text-right">
                    <CompanyLink name={a.awardedTo} onClick={() => onCompany(a.winnerKey, a.awardedTo)} className="text-[13px] font-medium" />
                    <p className="text-xs text-muted-foreground">
                      {formatLakhCrore(a.valueBdt)} · {a.procurementMethod || "—"}
                      {a.signingDate ? ` · ${formatDate(a.signingDate)}` : ""}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
            <Pagination page={page} pageSize={PAGE_SIZE} total={data.total} onPageChange={setPage} />
          </>
        )}
      </CardContent>
    </Card>
  );
}

function SearchBox({ value, onChange, placeholder, label }: { value: string; onChange: (v: string) => void; placeholder: string; label: string }) {
  return (
    <div className="relative w-full sm:w-64">
      <Search className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-sage-500" aria-hidden />
      <Input aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className="pl-8" />
    </div>
  );
}
