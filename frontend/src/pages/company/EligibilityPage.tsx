import { ArrowLeft, ArrowRight, ListChecks, Printer, RotateCw, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { MATCH_LABEL_TEXT, MatchLabelBadge } from "@/components/common/badges";
import { EligibilityResult } from "@/components/match/EligibilityResult";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatDateTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { companyService, matchService, tenderService } from "@/services";
import { errorMessage } from "@/services/http";
import type { MatchLabel, MatchResult } from "@/types/match";

type Filter = "all" | MatchLabel;

export function EligibilityListPage() {
  const { toast } = useToast();
  const results = useAsync(() => matchService.listResults());
  const [filter, setFilter] = useState<Filter>("all");
  const [checking, setChecking] = useState<string | null>(null);

  // Open tenders whose requirements are reviewed and not yet checked.
  const ready = useAsync(async () => {
    const [it, sw] = await Promise.all([
      tenderService.list({ domain: "IT Services", status: "open", pageSize: 200 }),
      tenderService.list({ domain: "Software", status: "open", pageSize: 200 }),
    ]);
    return [...it.items, ...sw.items].filter((t) => t.requirementSetStatus === "complete");
  });

  const checkedIds = new Set((results.data ?? []).map((r) => r.tenderId));
  const notChecked = (ready.data ?? []).filter((t) => !checkedIds.has(t.id));
  const list = (results.data ?? []).filter((r) => filter === "all" || r.label === filter);
  const count = (l: MatchLabel) => (results.data ?? []).filter((r) => r.label === l).length;

  const check = async (tenderId: string) => {
    setChecking(tenderId);
    try {
      const r = await matchService.checkEligibility(tenderId);
      results.setData((prev) => [r, ...(prev ?? []).filter((x) => x.tenderId !== tenderId)]);
      toast({ tone: "success", title: `Result: ${MATCH_LABEL_TEXT[r.label]}`, description: "Open the result to see the explanation." });
    } catch (err) {
      toast({ tone: "error", title: "Eligibility check failed", description: errorMessage(err) });
    } finally {
      setChecking(null);
    }
  };

  return (
    <>
      <PageHeader
        title="Eligibility & Match Results"
        description="Preliminary results for tenders whose requirements an administrator has reviewed."
      />

      {notChecked.length > 0 && (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="size-4 text-primary" aria-hidden /> Ready to check
            </CardTitle>
            <CardDescription>Open tenders with reviewed requirements that you have not checked yet</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="divide-y">
              {notChecked.map((t) => (
                <li key={t.id} className="flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <Link to={paths.company.tender(t.id)} className="line-clamp-1 text-[13.5px] font-medium hover:text-primary">
                      {t.title}
                    </Link>
                    <ClosingIn closingAt={t.closingAt} />
                  </div>
                  <Button size="sm" onClick={() => check(t.id)} loading={checking === t.id} className="shrink-0">
                    Check eligibility
                  </Button>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs
          ariaLabel="Filter results by label"
          value={filter}
          onChange={setFilter}
          items={[
            { value: "all", label: "All", count: results.data?.length ?? 0 },
            { value: "relevant", label: "Relevant", count: count("relevant") },
            { value: "possibly_relevant", label: "Possibly Relevant", count: count("possibly_relevant") },
            { value: "not_eligible", label: "Not Eligible", count: count("not_eligible") },
          ]}
        />
      </div>

      {results.error ? (
        <ErrorState message={results.error} onRetry={results.reload} />
      ) : results.loading ? (
        <LoadingRows rows={4} className="[&>div]:h-24" />
      ) : list.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title={filter === "all" ? "No eligibility checks yet" : `No “${MATCH_LABEL_TEXT[filter as MatchLabel]}” results`}
          description="Open an IT Services or Software tender with reviewed requirements and choose “Check eligibility”."
          action={<ButtonLink to={`${paths.company.tenders}?domain=Software`} variant="outline" size="sm">Find tenders</ButtonLink>}
        />
      ) : (
        <div className="space-y-3">
          {list.map((r) => (
            <ResultRow key={r.id} result={r} />
          ))}
        </div>
      )}
      <DemoNotice className="mt-5">Results on this page were produced in demo mode from illustrative requirements.</DemoNotice>
    </>
  );
}

function ResultRow({ result }: { result: MatchResult }) {
  const fails = result.checks.filter((c) => c.outcome === "fail").length;
  const gaps = result.checks.filter((c) => c.outcome === "missing" || c.outcome === "unverified").length;
  return (
    <Link
      to={paths.company.eligibilityResult(result.tenderId)}
      className="group flex flex-col gap-3 rounded-xl border bg-card p-4 shadow-card transition-[border-color,box-shadow] hover:border-sage-300 hover:shadow-pop md:flex-row md:items-center md:justify-between"
    >
      <div className="min-w-0">
        <div className="mb-1 flex flex-wrap items-center gap-2">
          <MatchLabelBadge label={result.label} />
          <span className="text-[11px] text-muted-foreground">e-GP ID {result.tender.egpTenderId}</span>
        </div>
        <p className="line-clamp-1 text-[14px] font-medium group-hover:text-primary">{result.tender.title}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">
          {result.checks.length} requirements · {fails} failed · {gaps} missing or unverified · checked {formatDateTime(result.computedAt)}
        </p>
      </div>
      <span className="inline-flex shrink-0 items-center gap-1 text-[13px] font-medium text-primary">
        View explanation <ArrowRight className="size-3.5" aria-hidden />
      </span>
    </Link>
  );
}

export function EligibilityResultPage() {
  const { tenderId = "" } = useParams();
  const { toast } = useToast();
  const result = useAsync(() => matchService.getResult(tenderId), [tenderId]);
  const profile = useAsync(() => companyService.getProfile(), []);
  const [checking, setChecking] = useState(false);

  const recheck = async () => {
    setChecking(true);
    try {
      result.setData(await matchService.checkEligibility(tenderId));
      toast({ tone: "success", title: "Eligibility checked again" });
    } catch (err) {
      toast({ tone: "error", title: "Eligibility check failed", description: errorMessage(err) });
    } finally {
      setChecking(false);
    }
  };

  return (
    <>
      <Link data-print="hide" to={paths.company.eligibility} className="mb-4 inline-flex items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden /> All results
      </Link>
      {result.error ? (
        <ErrorState message={result.error} onRetry={result.reload} />
      ) : result.loading ? (
        <LoadingRows rows={5} />
      ) : !result.data ? (
        <EmptyState
          icon={ListChecks}
          title="No result for this tender yet"
          description="Run the eligibility check from the tender details page."
          action={<ButtonLink to={paths.company.tender(tenderId)} size="sm">Open tender</ButtonLink>}
        />
      ) : (
        <>
          <div className="print-only mb-6 border-b pb-4">
            <p className="text-xs font-semibold uppercase tracking-[0.12em] text-muted-foreground">TenderIQ Bangladesh · Preliminary eligibility report</p>
            <h1 className="mt-2 text-xl font-semibold">{profile.data?.legalName ?? "Company"}</h1>
            <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 text-[13px]">
              <dt className="text-muted-foreground">e-GP tender ID</dt>
              <dd>{result.data.tender.egpTenderId}</dd>
              <dt className="text-muted-foreground">Procuring entity</dt>
              <dd>{result.data.tender.organization}</dd>
              <dt className="text-muted-foreground">Closing</dt>
              <dd>{formatDateTime(result.data.tender.closingAt)}</dd>
              <dt className="text-muted-foreground">Checked</dt>
              <dd>{formatDateTime(result.data.computedAt)}</dd>
              <dt className="text-muted-foreground">Report printed</dt>
              <dd>{formatDateTime(new Date().toISOString())}</dd>
            </dl>
          </div>
          <PageHeader
            title="Eligibility result"
            description={result.data.tender.title}
            actions={
              <div data-print="hide" className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => window.print()} title="Opens the print dialog; choose “Save as PDF” to download">
                  <Printer /> Print / Save as PDF
                </Button>
                <ButtonLink to={paths.company.tender(tenderId)} variant="outline">
                  Tender details
                </ButtonLink>
                <Button onClick={recheck} loading={checking} disabled={result.data.tender.status === "closed"}>
                  {!checking && <RotateCw />} Check again
                </Button>
              </div>
            }
          />
          <Card>
            <CardContent className="pt-5">
              <EligibilityResult result={result.data} />
            </CardContent>
          </Card>
          <p className="print-only mt-6 border-t pt-3 text-[11px] text-muted-foreground">
            Preliminary result based on the company profile and administrator-reviewed requirements. It does not guarantee eligibility or tender success; confirm against the
            official tender document on e-GP. Generated by TenderIQ Bangladesh.
          </p>
        </>
      )}
    </>
  );
}
