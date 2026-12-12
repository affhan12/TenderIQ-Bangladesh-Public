import { CalendarClock, CircleHelp, FileStack, Radio, ShieldCheck, Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { AreaChart } from "@/components/charts/AreaChart";
import { ColumnChart } from "@/components/charts/ColumnChart";
import { DonutChart } from "@/components/charts/DonutChart";
import { HBarChart } from "@/components/charts/HBarChart";
import { RadialGauge } from "@/components/charts/RadialGauge";
import { SegmentedBar } from "@/components/charts/SegmentedBar";
import { StackedBarChart } from "@/components/charts/StackedBarChart";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { ErrorState, LoadingCards, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAsync } from "@/hooks/useAsync";
import { NEUTRAL, SERIES } from "@/lib/chartColors";
import { formatNumber } from "@/lib/format";
import { paths } from "@/routes/paths";
import { adminService } from "@/services";
import { DOMAINS } from "@/types/tender";

/** The 9 domains added on 6 Dec 2026 (keyword rules only). */
const NEW_DOMAINS = new Set<string>(DOMAINS.slice(10));

/** Keep the first n named counts and fold the rest into "Other". */
function topWithOther(rows: { name: string; count: number }[], n: number) {
  const head = rows.slice(0, n);
  const rest = rows.slice(n).reduce((s, r) => s + r.count, 0);
  return rest > 0 ? [...head, { name: "Other", count: rest }] : head;
}

const dayLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const shortOrg = (name: string) => {
  const last = name.split(",").map((p) => p.trim()).filter(Boolean);
  const text = last.length > 2 ? last.slice(-2).join(", ") : name;
  return text.length > 60 ? `${text.slice(0, 57)}…` : text;
};

/** Chart rows are keyed by label, so shortened names that collide get a number. */
function uniqueLabels<T extends { label: string }>(rows: T[]): T[] {
  const seen = new Map<string, number>();
  return rows.map((r) => {
    const n = (seen.get(r.label) ?? 0) + 1;
    seen.set(r.label, n);
    return n === 1 ? r : { ...r, label: `${r.label} (${n})` };
  });
}

export default function TenderStatisticsPage() {
  const { data, error, loading, reload } = useAsync(() => adminService.statistics());

  return (
    <>
      <PageHeader
        title="Tender Statistics"
        description="Volume and sources of tenders in TenderIQ, their domains and procuring entities, and their readiness for eligibility matching."
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <div className="space-y-6">
          <LoadingCards />
          <LoadingRows rows={6} className="[&>div]:h-40" />
        </div>
      ) : (
        <div className="space-y-8">
          {data.totals && (
            <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
              <StatCard
                label="Total tenders"
                value={formatNumber(data.totals.total)}
                hint={`${formatNumber(data.totals.scraped)} from the daily scraper · ${formatNumber(data.totals.imported)} from the research dataset`}
                icon={FileStack}
                tone="green"
              />
              <StatCard
                label="Open tenders"
                value={formatNumber(data.totals.open)}
                hint={`${formatNumber(data.totals.closingNext7Days)} closing within 7 days`}
                icon={CalendarClock}
                tone="blue"
              />
              <StatCard label="Published (last 7 days)" value={formatNumber(data.totals.publishedLast7Days)} hint="Newly published on e-GP" icon={Radio} tone="sage" />
              <StatCard
                label="Unclassified tenders"
                value={formatNumber(data.totals.unclassified)}
                hint={data.totals.total ? `${Math.round((data.totals.unclassified / data.totals.total) * 100)}% of all tenders; assign in Tender Management` : undefined}
                icon={CircleHelp}
                tone="amber"
                to={paths.admin.tenders}
              />
            </div>
          )}

          {data.totals && (
            <Section title="Overview" description="Key shares of the tender database">
              <div className="grid gap-4 sm:grid-cols-3">
                <Card>
                  <CardContent className="flex justify-center pt-6">
                    <RadialGauge value={data.totals.open} max={data.totals.total} caption={`${formatNumber(data.totals.open)} of ${formatNumber(data.totals.total)}`} label="Tenders open for submission" color={SERIES[0]} />
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="flex justify-center pt-6">
                    <RadialGauge
                      value={data.totals.total - data.totals.unclassified}
                      max={data.totals.total}
                      caption={`${formatNumber(data.totals.total - data.totals.unclassified)} labelled`}
                      label="Tenders with a procurement domain"
                      color={SERIES[1]}
                    />
                  </CardContent>
                </Card>
                <Card>
                  <CardContent className="flex justify-center pt-6">
                    <RadialGauge
                      value={data.matchingScope.withReviewedRequirements}
                      max={data.matchingScope.inScopeOpen}
                      caption={`${formatNumber(data.matchingScope.withReviewedRequirements)} of ${formatNumber(data.matchingScope.inScopeOpen)}`}
                      label="In-scope open tenders ready for matching"
                      color={SERIES[3]}
                    />
                  </CardContent>
                </Card>
              </div>
            </Section>
          )}

          <Section title="Activity" description="Newly published tenders and upcoming closing dates">
            <div className="grid gap-6 2xl:grid-cols-2">
              {data.publishedByDay && data.publishedByDay.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Tenders published per day</CardTitle>
                    <CardDescription>Last 30 days (Dhaka time). Days with low counts are days not covered by the daily scraper, which started on 22 November.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <AreaChart ariaLabel="Tenders published per day, last 30 days" data={data.publishedByDay.map((d) => ({ label: dayLabel(d.day), value: d.count }))} valueLabel="Published" />
                  </CardContent>
                </Card>
              )}
              <Card>
                <CardHeader>
                  <CardTitle>Open tenders closing per week</CardTitle>
                  <CardDescription>Weeks start on Monday</CardDescription>
                </CardHeader>
                <CardContent>
                  {data.closingByWeek.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No open tenders.</p>
                  ) : (
                    <ColumnChart ariaLabel="Open tenders closing per week" color={SERIES[1]} valueLabel="Closing" data={data.closingByWeek.map((w) => ({ label: dayLabel(w.weekStart), value: w.count }))} />
                  )}
                </CardContent>
              </Card>
            </div>
          </Section>

          <Section title="Domains" description="Procurement domains of the tenders and the source of each domain label">
            <div className="grid gap-6 xl:grid-cols-3">
              <Card className="xl:col-span-2">
                <CardHeader>
                  <CardTitle>Open and closed tenders by domain</CardTitle>
                  <CardDescription>Ten largest domains</CardDescription>
                </CardHeader>
                <CardContent>
                  <StackedBarChart
                    ariaLabel="Open and closed tenders by domain"
                    series={[
                      { key: "open", label: "Open", color: SERIES[0] },
                      { key: "closed", label: "Closed", color: SERIES[1] },
                    ]}
                    rows={[...data.byDomain]
                      .sort((a, b) => b.open + b.closed - (a.open + a.closed))
                      .slice(0, 10)
                      .map((d) => ({ label: d.domain, values: { open: d.open, closed: d.closed } }))}
                  />
                </CardContent>
              </Card>
              {data.labelSources && data.labelSources.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <Sparkles className="size-4 text-primary" aria-hidden /> Source of domain labels
                    </CardTitle>
                    <CardDescription>Priority: administrator, then e-GP collection label, then keyword rule</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <DonutChart ariaLabel="Domain label source" centerLabel="tenders" data={data.labelSources.map((s, i) => ({ label: s.name, value: s.count, color: s.name === "Unclassified" ? NEUTRAL : SERIES[i] }))} />
                  </CardContent>
                </Card>
              )}
              <Card className="xl:col-span-3">
                <CardHeader>
                  <CardTitle>All domains</CardTitle>
                  <CardDescription>A tender may belong to more than one domain. Select a domain or a figure to open the corresponding tenders.</CardDescription>
                </CardHeader>
                <CardContent className="px-0 pb-0">
                  <DomainTable rows={data.byDomain} />
                </CardContent>
              </Card>
            </div>
          </Section>

          <Section title="Procuring entities and tender types" description="Organizations issuing the tenders and the type of procurement">
            <div className="grid gap-6 xl:grid-cols-3">
              {data.topOrganizations && data.topOrganizations.length > 0 && (
                <Card className="xl:col-span-2">
                  <CardHeader>
                    <CardTitle>Organizations with the most open tenders</CardTitle>
                    <CardDescription>Ten organizations; names are shortened to the office (last parts of the e-GP name)</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <HBarChart ariaLabel="Organizations with the most open tenders" data={uniqueLabels(data.topOrganizations.map((o) => ({ label: shortOrg(o.name), value: o.count })))} />
                  </CardContent>
                </Card>
              )}
              {data.byTenderType && data.byTenderType.length > 0 && (
                <Card>
                  <CardHeader>
                    <CardTitle>Tender type</CardTitle>
                    <CardDescription>As listed by e-GP</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <DonutChart ariaLabel="Tenders by type" centerLabel="tenders" data={topWithOther(data.byTenderType, 5).map((t, i) => ({ label: t.name, value: t.count, color: t.name === "Other" ? NEUTRAL : SERIES[i] }))} />
                  </CardContent>
                </Card>
              )}
              <Card className={data.byPortalStatus && data.byPortalStatus.length > 0 ? "" : "xl:col-span-3"}>
                <CardHeader>
                  <CardTitle>Procurement methods</CardTitle>
                  <CardDescription>OTM: open tendering method; LTM: limited tendering method; RFQ: request for quotation</CardDescription>
                </CardHeader>
                <CardContent>
                  <HBarChart ariaLabel="Tenders by procurement method" data={data.byProcurementMethod.slice(0, 8).map((m) => ({ label: m.method, value: m.count }))} />
                </CardContent>
              </Card>
              {data.byPortalStatus && data.byPortalStatus.length > 0 && (
                <Card className="xl:col-span-2">
                  <CardHeader>
                    <CardTitle>e-GP status of scraped tenders</CardTitle>
                    <CardDescription>Status shown on e-GP at the most recent collection</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <HBarChart ariaLabel="e-GP status of scraped tenders" data={data.byPortalStatus.map((s) => ({ label: s.name, value: s.count }))} />
                  </CardContent>
                </Card>
              )}
            </div>
          </Section>

          <Section title="Matching readiness" description="Eligibility matching requires a requirement list reviewed by an administrator">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="size-4 text-primary" aria-hidden /> Requirement review pipeline
                </CardTitle>
                <CardDescription>Requirement status of all tenders</CardDescription>
              </CardHeader>
              <CardContent>
                <SegmentedBar
                  ariaLabel="Requirement set status of all tenders"
                  data={[
                    { label: "Reviewed", value: data.byRequirementStatus.complete, color: SERIES[0] },
                    { label: "Awaiting review", value: data.byRequirementStatus.pending_review, color: SERIES[4] },
                    { label: "Extraction in progress", value: data.byRequirementStatus.extracting, color: SERIES[1] },
                    { label: "No tender document", value: data.byRequirementStatus.no_document, color: NEUTRAL },
                  ]}
                />
              </CardContent>
            </Card>
          </Section>

          <DemoNotice>Statistics are calculated from the demo sample (460 tenders) of the existing e-GP dataset.</DemoNotice>
        </div>
      )}
    </>
  );
}

function Section({ title, description, children }: { title: string; description: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <div>
        <h2 className="text-[15px] font-semibold">{title}</h2>
        <p className="text-[13px] text-muted-foreground">{description}</p>
      </div>
      {children}
    </section>
  );
}

/** Tender Management filtered by domain (and status); it reads ?domain= and ?status= from the URL. */
function domainLink(domain: string, status?: "open" | "closed") {
  const q = new URLSearchParams({ domain });
  if (status) q.set("status", status);
  return `${paths.admin.tenders}?${q.toString()}`;
}

function DomainTable({ rows }: { rows: { domain: string; open: number; closed: number }[] }) {
  const sorted = [...rows].sort((a, b) => b.open + b.closed - (a.open + a.closed));
  const max = Math.max(1, ...sorted.map((d) => d.open + d.closed));
  return (
    <Table>
      <TableHeader>
        <TableRow className="hover:bg-transparent">
          <TableHead>Domain</TableHead>
          <TableHead className="w-[34%]">Share</TableHead>
          <TableHead className="text-right">Open</TableHead>
          <TableHead className="text-right">Closed</TableHead>
          <TableHead className="text-right">Total</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {sorted.map((d) => {
          const total = d.open + d.closed;
          return (
            <TableRow key={d.domain}>
              <TableCell>
                <span className="flex items-center gap-2">
                  <Link to={domainLink(d.domain)} className="font-medium hover:text-primary hover:underline" title={`Show ${d.domain} tenders`}>
                    {d.domain}
                  </Link>
                  {NEW_DOMAINS.has(d.domain) && <Badge variant="info">New</Badge>}
                </span>
              </TableCell>
              <TableCell>
                <div className="flex h-2.5 w-full gap-[2px] overflow-hidden rounded-full bg-sage-100" aria-hidden>
                  <div className="h-full" style={{ width: `${(d.open / max) * 100}%`, background: SERIES[0] }} />
                  <div className="h-full" style={{ width: `${(d.closed / max) * 100}%`, background: SERIES[1] }} />
                </div>
              </TableCell>
              <TableCell className="text-right tabular-nums">
                <Link to={domainLink(d.domain, "open")} className="hover:text-primary hover:underline" title={`Show open ${d.domain} tenders`}>
                  {formatNumber(d.open)}
                </Link>
              </TableCell>
              <TableCell className="text-right tabular-nums text-muted-foreground">
                <Link to={domainLink(d.domain, "closed")} className="hover:text-primary hover:underline" title={`Show closed ${d.domain} tenders`}>
                  {formatNumber(d.closed)}
                </Link>
              </TableCell>
              <TableCell className="text-right font-medium tabular-nums">{formatNumber(total)}</TableCell>
            </TableRow>
          );
        })}
      </TableBody>
      <caption className="caption-bottom px-4 py-3 text-left text-xs text-muted-foreground">
        Bar: <span style={{ color: SERIES[0] }}>■</span> open, <span style={{ color: SERIES[1] }}>■</span> closed. “New” marks domains added on 6 December 2026 for scraped tenders (keyword rules).
      </caption>
    </Table>
  );
}
