import { ArrowLeft, Bookmark, BookmarkCheck, Building, Columns3, ListChecks, Printer, ShieldAlert, Sparkles } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { WhoUsuallyWins } from "@/components/award/WhoUsuallyWins";
import { ClosingIn } from "@/components/common/ClosingIn";
import { DemoTag } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState, LoadingRows } from "@/components/common/States";
import { DomainSourceTag, MatchLabelBadge, RequirementSetBadge, TenderStatusBadge } from "@/components/common/badges";
import { EligibilityResult } from "@/components/match/EligibilityResult";
import { SelfReviewPanel } from "@/components/match/SelfReviewPanel";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { BidChecklistCard } from "@/components/tracking/BidChecklist";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { MAX_COMPARE, toggleCompare, useCompareList } from "@/lib/compare";
import { formatDateTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { matchService, tenderService, trackingService } from "@/services";
import { errorMessage } from "@/services/http";
import type { MatchResult } from "@/types/match";
import { MATCHING_DOMAINS } from "@/types/tender";
import { TRACKING_STATUS_LABELS } from "@/types/tracking";

export default function TenderDetailsPage() {
  const { tenderId = "" } = useParams();
  const { toast } = useToast();
  const tender = useAsync(() => tenderService.get(tenderId), [tenderId]);
  const availability = useAsync(() => matchService.availability(tenderId), [tenderId]);
  const existing = useAsync(() => matchService.getResult(tenderId), [tenderId]);
  const tracked = useAsync(() => trackingService.list(), [tenderId]);
  const [result, setResult] = useState<MatchResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [saving, setSaving] = useState(false);

  const compareIds = useCompareList();
  const inCompare = compareIds.includes(tenderId);
  const compare = () => {
    const r = toggleCompare(tenderId);
    if (r === "full") toast({ tone: "error", title: `You can compare up to ${MAX_COMPARE} tenders`, description: "Remove one on the Compare page first." });
    else if (r === "added") toast({ tone: "success", title: "Added to comparison", description: `${compareIds.length + 1} of ${MAX_COMPARE} selected. Open Compare in the menu.` });
  };

  const shown = result ?? existing.data ?? null;
  const trackedItem = tracked.data?.find((x) => x.tenderId === tenderId);

  const check = async () => {
    setChecking(true);
    try {
      const r = await matchService.checkEligibility(tenderId);
      setResult(r);
      toast({ tone: "success", title: "Eligibility checked", description: "See the explanation for each requirement below." });
    } catch (err) {
      toast({ tone: "error", title: "Eligibility check failed", description: errorMessage(err) });
    } finally {
      setChecking(false);
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const item = await trackingService.save(tenderId);
      tracked.setData((prev) => [item, ...(prev ?? [])]);
      toast({ tone: "success", title: "Tender saved", description: "Track its status under Saved & Tracked." });
    } catch (err) {
      toast({ tone: "error", title: "Could not save tender", description: errorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  if (tender.error) {
    return (
      <>
        <BackLink />
        <ErrorState message={tender.error} onRetry={tender.reload} />
      </>
    );
  }
  if (tender.loading || !tender.data) {
    return (
      <>
        <BackLink />
        <LoadingRows rows={5} />
      </>
    );
  }

  const t = tender.data;
  const domain = primaryDomain(t);
  const inScope = domain ? MATCHING_DOMAINS.includes(domain) : false;
  const modelSuggestion = t.domains.find((d) => d.source === "model");

  return (
    <>
      <BackLink />
      <PageHeader
        title={t.title.length > 140 ? `${t.title.slice(0, 140)}…` : t.title}
        eyebrow={
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant={inScope ? "info" : "neutral"}>{domain}</Badge>
            <TenderStatusBadge status={t.status} />
            {inScope && <RequirementSetBadge status={t.requirementSetStatus} />}
            <DemoTag />
          </div>
        }
        description={
          <span className="flex items-center gap-1.5">
            <Building className="size-3.5 shrink-0" aria-hidden /> {t.organization}
          </span>
        }
        actions={
          <>
            <Button variant={inCompare ? "secondary" : "outline"} onClick={compare} title={inCompare ? "Remove from comparison" : "Add to comparison"}>
              <Columns3 /> {inCompare ? "In comparison" : "Compare"}
            </Button>
            {trackedItem ? (
              <ButtonLink to={paths.company.tracked} variant="secondary">
                <BookmarkCheck /> Tracked · {TRACKING_STATUS_LABELS[trackedItem.status]}
              </ButtonLink>
            ) : (
              <Button variant="outline" onClick={save} loading={saving} disabled={tracked.loading}>
                {!saving && <Bookmark />} Save tender
              </Button>
            )}
          </>
        }
      />

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Tender details</CardTitle>
              <CardDescription>From the e-GP tender listing</CardDescription>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-x-6 gap-y-4 text-sm sm:grid-cols-2">
                <Detail label="e-GP tender ID" value={t.egpTenderId} />
                <Detail label="Procurement method" value={t.procurementMethod} />
                <Detail label="Published" value={formatDateTime(t.publishedAt)} />
                <Detail label="Closing" value={<ClosingIn closingAt={t.closingAt} className="text-sm" />} />
                <Detail label="Tender type" value={t.tenderType || "—"} />
                <Detail label="Portal category" value={t.portalCategory} />
                <div className="sm:col-span-2">
                  <dt className="text-xs text-muted-foreground">Full title</dt>
                  <dd className="mt-0.5 leading-relaxed">{t.title}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Procurement domain</CardTitle>
              <CardDescription>Portal category and machine-learning suggestion are labelled separately</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {t.domains.map((d) => (
                <div key={d.source} className="flex items-center justify-between rounded-lg border px-3 py-2">
                  <span className="text-sm font-medium">{d.domain}</span>
                  <DomainSourceTag source={d.source} />
                </div>
              ))}
              {!modelSuggestion && (
                <p className="flex items-start gap-2 text-[13px] text-muted-foreground">
                  <Sparkles className="mt-0.5 size-3.5 shrink-0" aria-hidden />
                  The ML-suggested domain (existing TF-IDF + Linear SVM model) is provided by the backend and is not available in demo mode.
                </p>
              )}
            </CardContent>
          </Card>

          <WhoUsuallyWins tenderId={tenderId} />

          {shown && (
            <Card id="eligibility-result">
              <CardHeader>
                <CardTitle>Eligibility result</CardTitle>
              </CardHeader>
              <CardContent>
                <EligibilityResult result={shown} />
              </CardContent>
            </Card>
          )}
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ListChecks className="size-4 text-primary" aria-hidden /> Eligibility check
              </CardTitle>
              <CardDescription>Compare your profile with the reviewed requirements</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {availability.loading ? (
                <LoadingRows rows={2} />
              ) : availability.error ? (
                <Alert variant="danger">{availability.error}</Alert>
              ) : availability.data?.available ? (
                <>
                  {shown && (
                    <div className="flex items-center justify-between rounded-lg border bg-sage-25 px-3 py-2 text-[13px]">
                      <span className="text-muted-foreground">Latest result</span>
                      <MatchLabelBadge label={shown.label} />
                    </div>
                  )}
                  <Button className="w-full" onClick={check} loading={checking}>
                    {shown ? "Check again" : "Check eligibility"}
                  </Button>
                  {shown && (
                    <ButtonLink to={paths.company.eligibilityResult(tenderId)} variant="outline" className="w-full">
                      <Printer /> Report (print / PDF)
                    </ButtonLink>
                  )}
                  <p className="text-xs text-muted-foreground">
                    {availability.data.basis === "self"
                      ? "Uses the requirements you reviewed yourself (not verified by an administrator) and your current profile."
                      : "Uses your current company profile and documents. Update them first for the most accurate result."}
                  </p>
                </>
              ) : (
                <>
                  <Alert variant="warning">
                    <ShieldAlert aria-hidden />
                    <div>
                      <p className="font-medium">Eligibility check not available yet</p>
                      <p className="mt-0.5">{availability.data?.message}</p>
                      {availability.data?.reason === "company_not_verified" && (
                        <Link to={paths.company.documents} className="mt-1.5 inline-block font-medium text-primary hover:underline">
                          Go to Documents
                        </Link>
                      )}
                    </div>
                  </Alert>
                  {availability.data?.selfReviewPossible && (
                    <SelfReviewPanel
                      tenderId={tenderId}
                      onReady={() => {
                        availability.reload();
                        void check();
                      }}
                    />
                  )}
                </>
              )}
            </CardContent>
          </Card>

          <BidChecklistCard tenderId={tenderId} egpTenderId={t.egpTenderId} refreshKey={`${shown?.id ?? ""}:${trackedItem?.status ?? ""}`} onTrackingChange={tracked.reload} />
        </div>
      </div>
    </>
  );
}

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 font-medium">{value}</dd>
    </div>
  );
}

function BackLink() {
  return (
    <Link to={paths.company.tenders} className="mb-4 inline-flex items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground">
      <ArrowLeft className="size-4" aria-hidden /> Back to Tender Discovery
    </Link>
  );
}
