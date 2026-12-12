import { AlarmClock, ArrowRight, Bookmark, Briefcase, CircleAlert, Clock, FileCheck2, ListChecks, Search, Target } from "lucide-react";
import { Link } from "react-router-dom";
import { MarketInsights } from "@/components/award/MarketInsights";
import { VerificationBannerAuto } from "@/components/company/VerificationStatus";
import { NewTendersCard, RecommendedCard } from "@/components/dashboard/EngagementCards";
import { ColumnChart } from "@/components/charts/ColumnChart";
import { DonutChart } from "@/components/charts/DonutChart";
import { HBarChart } from "@/components/charts/HBarChart";
import { RadialGauge } from "@/components/charts/RadialGauge";
import { SegmentedBar } from "@/components/charts/SegmentedBar";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { StatCard } from "@/components/common/StatCard";
import { EmptyState, ErrorState, LoadingCards, LoadingRows } from "@/components/common/States";
import { ClosingIn } from "@/components/common/ClosingIn";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { NEUTRAL, SERIES } from "@/lib/chartColors";
import { formatNumber, relativeTime, timeLeft } from "@/lib/format";
import { paths } from "@/routes/paths";
import { companyService } from "@/services";
import { TRACKING_STATUS_LABELS, type TrackingStatus } from "@/types/tracking";

const weekLabel = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
const TRACKING_COLORS: Record<TrackingStatus, string> = { saved: NEUTRAL, preparing: SERIES[1], submitted: SERIES[3], won: SERIES[0], lost: SERIES[7] };

export default function CompanyDashboardPage() {
  const { data, error, loading, reload } = useAsync(() => companyService.dashboard());

  return (
    <>
      <PageHeader
        title="Company Dashboard"
        description="Open tenders in your business domains, preliminary eligibility results and tracked applications."
        actions={
          <ButtonLink to={paths.company.tenders}>
            <Search /> Find tenders
          </ButtonLink>
        }
      />
      {error ? (
        <ErrorState message={error} onRetry={reload} />
      ) : loading || !data ? (
        <div className="space-y-6">
          <LoadingCards />
          <LoadingRows rows={4} />
        </div>
      ) : (
        <div className="space-y-6">
          <VerificationBannerAuto />
          {(data.deadlineAlerts?.length ?? 0) > 0 && (
            <Card className="border-amber-300 bg-amber-50/60">
              <CardContent className="pt-5">
                <div className="flex items-start gap-3">
                  <AlarmClock className="mt-0.5 size-5 shrink-0 text-amber-600" aria-hidden />
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium">
                      {data.deadlineAlerts!.length === 1 ? "1 tracked tender closes" : `${data.deadlineAlerts!.length} tracked tenders close`} within 3 days
                    </p>
                    <p className="mt-0.5 text-[13px] text-muted-foreground">Submit the tender on e-GP before the closing time, then mark it as submitted in TenderIQ.</p>
                    <ul className="mt-3 space-y-2">
                      {data.deadlineAlerts!.map((a) => (
                        <li key={a.trackingId} className="flex flex-col gap-1 rounded-lg border border-amber-200 bg-card px-3 py-2 sm:flex-row sm:items-center sm:justify-between">
                          <Link to={paths.company.tender(a.tender.id)} className="min-w-0 truncate text-[13px] font-medium hover:underline">
                            {a.tender.egpTenderId} · {a.tender.title}
                          </Link>
                          <span className="shrink-0 text-xs font-medium text-amber-800">
                            {timeLeft(a.hoursLeft)} · {TRACKING_STATUS_LABELS[a.status]}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}
          {data.newTenders && <NewTendersCard data={data.newTenders} onSeen={reload} />}
          {data.profileCompletion.percent < 100 && (
            <Card className="border-amber-200 bg-amber-50/50">
              <CardContent className="flex flex-col gap-4 pt-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex gap-3">
                  <CircleAlert className="mt-0.5 size-5 shrink-0 text-amber-600" aria-hidden />
                  <div>
                    <p className="text-sm font-medium">Your company profile is {data.profileCompletion.percent}% complete</p>
                    <p className="mt-0.5 text-[13px] text-muted-foreground">Missing: {data.profileCompletion.missing.join(", ")}. Missing information is reported as “Missing” in eligibility checks.</p>
                  </div>
                </div>
                <ButtonLink to={paths.company.profile} variant="outline" size="sm" className="shrink-0">Complete profile</ButtonLink>
              </CardContent>
            </Card>
          )}

          <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
            <StatCard label="Relevant tenders" value={formatNumber(data.relevantOpenTenders)} hint="Open tenders in your business domains" icon={Target} tone="blue" to={paths.company.tenders} />
            <StatCard label="Matched tenders" value={formatNumber(data.matchedTenders)} hint="Checked as Relevant or Possibly Relevant" icon={ListChecks} tone="green" to={paths.company.eligibility} />
            <StatCard label="Saved tenders" value={formatNumber(data.savedTenders)} hint="Bookmarked for later" icon={Bookmark} tone="sage" to={paths.company.tracked} />
            <StatCard label="Tracked applications" value={formatNumber(data.trackedApplications)} hint="Preparing, submitted, won or lost" icon={Briefcase} tone="amber" to={paths.company.tracked} />
          </div>

          <RecommendedCard items={data.recommendations ?? []} />

          <div className="grid gap-6 xl:grid-cols-3">
            <Card className="xl:col-span-2">
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Recent tender opportunities</CardTitle>
                  <CardDescription>Most recently published open tenders in your business domains</CardDescription>
                </div>
                <Link to={paths.company.tenders} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                  Browse all <ArrowRight className="size-3.5" aria-hidden />
                </Link>
              </CardHeader>
              <CardContent>
                {data.recentOpportunities.length === 0 ? (
                  <EmptyState
                    icon={Search}
                    title="No open tenders in your business domains"
                    description="Add business domains to the company profile or browse all tenders."
                    action={
                      <ButtonLink to={paths.company.profile} variant="outline" size="sm">Edit domains</ButtonLink>
                    }
                  />
                ) : (
                  <ul className="divide-y">
                    {data.recentOpportunities.map((t) => (
                      <li key={t.id} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
                        <div className="min-w-0">
                          <Link to={paths.company.tender(t.id)} className="line-clamp-1 text-[13.5px] font-medium hover:text-primary">
                            {t.title}
                          </Link>
                          <p className="truncate text-xs text-muted-foreground">{t.organization}</p>
                        </div>
                        <div className="flex shrink-0 items-center gap-3">
                          <Badge variant="info">{primaryDomain(t)}</Badge>
                          <ClosingIn closingAt={t.closingAt} />
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Match overview</CardTitle>
                <CardDescription>Preliminary eligibility results of your company</CardDescription>
              </CardHeader>
              <CardContent>
                <DonutChart
                  ariaLabel="Eligibility results by label"
                  centerLabel="checked"
                  data={[
                    { label: "Relevant", value: data.matchOverview.relevant, color: "var(--color-primary)" },
                    { label: "Possibly Relevant", value: data.matchOverview.possibly_relevant, color: "var(--color-softblue-400)" },
                    { label: "Not Eligible (preliminary)", value: data.matchOverview.not_eligible, color: "var(--color-sage-300)" },
                  ]}
                />
                <Link to={paths.company.eligibility} className="mt-4 inline-flex items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                  View all results <ArrowRight className="size-3.5" aria-hidden />
                </Link>
              </CardContent>
            </Card>
          </div>

          {((data.closingByWeek?.length ?? 0) > 0 || (data.openByDomain?.length ?? 0) > 0) && (
            <div className="grid gap-6 xl:grid-cols-3">
              <Card className="xl:col-span-2">
                <CardHeader>
                  <CardTitle>Upcoming closing dates</CardTitle>
                  <CardDescription>Open tenders in your business domains closing per week (weeks start on Monday)</CardDescription>
                </CardHeader>
                <CardContent>
                  {(data.closingByWeek?.length ?? 0) === 0 ? (
                    <p className="text-sm text-muted-foreground">No open tenders in your business domains.</p>
                  ) : (
                    <ColumnChart ariaLabel="Open tenders in your domains closing per week" color={SERIES[1]} valueLabel="Closing" data={data.closingByWeek!.map((w) => ({ label: weekLabel(w.weekStart), value: w.count }))} />
                  )}
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Open tenders by domain</CardTitle>
                  <CardDescription>Your business domains</CardDescription>
                </CardHeader>
                <CardContent>
                  {(data.openByDomain?.length ?? 0) === 0 ? (
                    <p className="text-sm text-muted-foreground">No business domains have been added to the profile.</p>
                  ) : (
                    <HBarChart ariaLabel="Open tenders by business domain" data={data.openByDomain!.map((d, i) => ({ label: d.domain, value: d.count, highlight: i === 0 }))} />
                  )}
                </CardContent>
              </Card>
            </div>
          )}

          <MarketInsights />

          <div className="grid gap-6 lg:grid-cols-2 xl:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Recent activities</CardTitle>
                <CardDescription>Actions on your account</CardDescription>
              </CardHeader>
              <CardContent>
                {data.recentActivities.length === 0 ? (
                  <EmptyState icon={Clock} title="No activity yet" description="Saved tenders, eligibility checks and profile changes are listed here." />
                ) : (
                  <ol className="relative space-y-4 border-l border-sage-200 pl-5">
                    {data.recentActivities.map((a) => (
                      <li key={a.id} className="relative">
                        <span className="absolute -left-[25px] top-1.5 size-2.5 rounded-full border-2 border-card bg-softblue-400" aria-hidden />
                        <p className="text-[13.5px]">{a.message}</p>
                        <p className="text-xs text-muted-foreground">{relativeTime(a.at)}</p>
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Application pipeline</CardTitle>
                  <CardDescription>Tracked tenders by status</CardDescription>
                </div>
                <Link to={paths.company.tracked} className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary hover:underline">
                  Tracked tenders <ArrowRight className="size-3.5" aria-hidden />
                </Link>
              </CardHeader>
              <CardContent>
                {(data.trackingByStatus ?? []).every((t) => t.count === 0) ? (
                  <EmptyState icon={Briefcase} title="No tracked tenders" description="Save a tender to start tracking its application." />
                ) : (
                  <SegmentedBar
                    ariaLabel="Tracked tenders by status"
                    data={(data.trackingByStatus ?? []).map((t) => ({ label: TRACKING_STATUS_LABELS[t.name] ?? t.name, value: t.count, color: TRACKING_COLORS[t.name] ?? NEUTRAL }))}
                  />
                )}
              </CardContent>
            </Card>
            <Card className="lg:col-span-2 xl:col-span-1">
              <CardHeader>
                <CardTitle>Profile completeness</CardTitle>
                <CardDescription>Used by every eligibility check</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex justify-center">
                  <RadialGauge value={data.profileCompletion.percent} size={132} caption="complete" label="Company profile" color={data.profileCompletion.percent === 100 ? SERIES[0] : SERIES[1]} />
                </div>
                <p className="flex items-start gap-2 text-[13px] text-muted-foreground">
                  <FileCheck2 className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
                  <span>{data.profileCompletion.missing.length === 0 ? "All profile sections are complete." : `Missing sections: ${data.profileCompletion.missing.join(", ")}.`}</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  <ButtonLink to={paths.company.profile} variant="outline" size="sm">Company profile</ButtonLink>
                  <ButtonLink to={paths.company.documents} variant="ghost" size="sm">Documents</ButtonLink>
                </div>
              </CardContent>
            </Card>
          </div>
          <DemoNotice>Counts and activities on this dashboard come from demo data stored in this browser.</DemoNotice>
        </div>
      )}
    </>
  );
}
