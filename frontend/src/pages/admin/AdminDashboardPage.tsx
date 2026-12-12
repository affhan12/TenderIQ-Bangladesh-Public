import { ArrowRight, ClipboardCheck, Clock, Database, FileStack, FileUp, Lock, Unlock, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { AreaChart } from "@/components/charts/AreaChart";
import { DonutChart } from "@/components/charts/DonutChart";
import { HBarChart } from "@/components/charts/HBarChart";
import { SegmentedBar } from "@/components/charts/SegmentedBar";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { EmptyState, ErrorState, LoadingCards, LoadingRows } from "@/components/common/States";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { NEUTRAL, SERIES } from "@/lib/chartColors";
import { formatNumber, relativeTime } from "@/lib/format";

const dayLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const VERIFICATION_COLORS: Record<string, string> = { Verified: SERIES[0], "Awaiting review": SERIES[4], Rejected: SERIES[7], "Documents missing": NEUTRAL };
import { paths } from "@/routes/paths";
import { adminService } from "@/services";
import { MATCHING_DOMAINS } from "@/types/tender";

export default function AdminDashboardPage() {
  const { data, error, loading, reload } = useAsync(() => adminService.dashboard());

  return (
    <>
      <PageHeader
        title="Admin Dashboard"
        description="Overview of tender data, requirement reviews and company accounts."
        actions={
          <>
            <ButtonLink to={paths.admin.pdfUpload} variant="outline">
              <FileUp /> Upload tender PDF
            </ButtonLink>
            <ButtonLink to={paths.admin.reviews}>
              <ClipboardCheck /> Review requirements
            </ButtonLink>
          </>
        }
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <div className="space-y-6">
          <LoadingCards count={5} className="xl:grid-cols-5" />
          <LoadingRows rows={4} />
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3 xl:grid-cols-5">
            <StatCard label="Total tenders" value={formatNumber(data.totalTenders)} hint="In the tender database" icon={FileStack} tone="blue" to={paths.admin.tenders} />
            <StatCard label="Open tenders" value={formatNumber(data.openTenders)} hint="Closing date not yet reached" icon={Unlock} tone="green" to={`${paths.admin.tenders}?status=open`} />
            <StatCard label="Closed tenders" value={formatNumber(data.closedTenders)} hint="Closing date has passed" icon={Lock} tone="sage" to={`${paths.admin.tenders}?status=closed`} />
            <StatCard label="Company users" value={formatNumber(data.totalCompanyUsers)} hint={`${formatNumber(data.activeCompanyUsers)} active accounts`} icon={Users} tone="blue" to={paths.admin.users} />
            <StatCard label="Pending reviews" value={formatNumber(data.pendingRequirementReviews)} hint="Requirement sets awaiting review" icon={ClipboardCheck} tone="amber" to={paths.admin.reviews} />
          </div>

          {((data.publishedByDay?.length ?? 0) > 0 || (data.companyVerification?.length ?? 0) > 0) && (
            <div className="grid gap-6 xl:grid-cols-3">
              {data.publishedByDay && data.publishedByDay.length > 0 && (
                <Card className="xl:col-span-2">
                  <CardHeader>
                    <CardTitle>Tenders published</CardTitle>
                    <CardDescription>Daily count for the last 30 days (Dhaka time)</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <AreaChart ariaLabel="Tenders published per day, last 30 days" height={200} valueLabel="Published" data={data.publishedByDay.map((d) => ({ label: dayLabel(d.day), value: d.count }))} />
                  </CardContent>
                </Card>
              )}
              {data.companyVerification && data.companyVerification.length > 0 && (
                <Card>
                  <CardHeader className="flex-row items-start justify-between gap-3">
                    <div>
                      <CardTitle>Company verification</CardTitle>
                      <CardDescription>Trade licence and TIN review status</CardDescription>
                    </div>
                    <Link to={paths.admin.verification} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                      Review <ArrowRight className="size-3.5" aria-hidden />
                    </Link>
                  </CardHeader>
                  <CardContent>
                    <DonutChart
                      ariaLabel="Company accounts by verification status"
                      centerLabel="companies"
                      data={data.companyVerification.map((v) => ({ label: v.name, value: v.count, color: VERIFICATION_COLORS[v.name] ?? NEUTRAL }))}
                    />
                  </CardContent>
                </Card>
              )}
            </div>
          )}

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Tenders by domain</CardTitle>
                  <CardDescription>Green bars indicate domains covered by eligibility matching</CardDescription>
                </div>
                <Link to={paths.admin.statistics} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                  Full statistics <ArrowRight className="size-3.5" aria-hidden />
                </Link>
              </CardHeader>
              <CardContent>
                <HBarChart
                  ariaLabel="Tenders by domain"
                  data={[...data.byDomain].sort((a, b) => b.count - a.count).map((d) => ({ label: d.domain, value: d.count, highlight: MATCHING_DOMAINS.includes(d.domain) }))}
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recent activities</CardTitle>
                <CardDescription>Latest administrative actions</CardDescription>
              </CardHeader>
              <CardContent>
                {data.recentActivities.length === 0 ? (
                  <EmptyState icon={Clock} title="No activity recorded" />
                ) : (
                  <ol className="relative space-y-4 border-l border-sage-200 pl-5">
                    {data.recentActivities.map((a) => (
                      <li key={a.id} className="relative">
                        <span className="absolute -left-[25px] top-1.5 size-2.5 rounded-full border-2 border-card bg-primary" aria-hidden />
                        <p className="text-[13px]">{a.message}</p>
                        <p className="text-xs text-muted-foreground">{relativeTime(a.at)}</p>
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
          </div>

          {data.byRequirementStatus && (
            <Card>
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Requirement review pipeline</CardTitle>
                  <CardDescription>Requirement status of all tenders</CardDescription>
                </div>
                <Link to={paths.admin.reviews} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                  Open reviews <ArrowRight className="size-3.5" aria-hidden />
                </Link>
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
          )}

          <div className="grid gap-4 md:grid-cols-3">
            {[
              { to: paths.admin.import, icon: Database, title: "Import e-GP dataset", text: "Validate a CSV file and import tenders without duplicates." },
              { to: paths.admin.pdfUpload, icon: FileUp, title: "Upload tender PDF", text: "Attach a tender document to start requirement extraction." },
              { to: paths.admin.users, icon: Users, title: "Manage company users", text: "Activate or deactivate company user accounts." },
            ].map((q) => (
              <Link key={q.to} to={q.to} className="group flex gap-3 rounded-xl border bg-card p-4 shadow-card transition-[border-color,box-shadow] hover:border-sage-300 hover:shadow-pop">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-sage-100 text-forest-700">
                  <q.icon className="size-4" aria-hidden />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-medium group-hover:text-primary">{q.title}</span>
                  <span className="block text-[13px] text-muted-foreground">{q.text}</span>
                </span>
              </Link>
            ))}
          </div>
          <DemoNotice>Figures come from the demo store: a 460-tender sample of the e-GP dataset and demo company accounts.</DemoNotice>
        </div>
      )}
    </>
  );
}
