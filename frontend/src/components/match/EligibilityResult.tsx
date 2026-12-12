import { Info } from "lucide-react";
import { MatchLabelBadge, OUTCOME_META, OutcomeBadge } from "@/components/common/badges";
import { DemoNotice } from "@/components/common/DemoNotice";
import { Alert } from "@/components/ui/alert";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { CheckOutcome, MatchResult } from "@/types/match";

const SUMMARY: Record<MatchResult["label"], string> = {
  relevant: "Every mandatory requirement passed with supporting evidence.",
  possibly_relevant: "No mandatory requirement failed, but some information is missing or unverified.",
  not_eligible: "At least one mandatory requirement failed based on your profile. This is preliminary and may rest on self-reported data.",
};

const ORDER: CheckOutcome[] = ["fail", "missing", "unverified", "pass"];

export function OutcomeCounts({ result }: { result: MatchResult }) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {ORDER.map((o) => {
        const n = result.checks.filter((c) => c.outcome === o).length;
        const m = OUTCOME_META[o];
        const Icon = m.icon;
        return (
          <div key={o} className="rounded-lg border bg-sage-25 px-3 py-2">
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Icon className={cn("size-3.5", o === "pass" ? "text-primary" : o === "fail" ? "text-destructive" : o === "unverified" ? "text-amber-600" : "text-sage-500")} aria-hidden />
              {m.text}
            </p>
            <p className="text-xl font-semibold tabular-nums">{n}</p>
          </div>
        );
      })}
    </div>
  );
}

export function EligibilityResult({ result }: { result: MatchResult }) {
  const checks = [...result.checks].sort((a, b) => ORDER.indexOf(a.outcome) - ORDER.indexOf(b.outcome));
  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <MatchLabelBadge label={result.label} />
            {result.basis === "self" && (
              <span className="rounded-md bg-amber-50 px-1.5 py-0.5 text-[11.5px] font-medium text-amber-800 ring-1 ring-amber-200" title="You reviewed the requirements yourself; an administrator has not verified them">
                Self-reviewed requirements
              </span>
            )}
            <span className="text-xs text-muted-foreground">Checked {formatDateTime(result.computedAt)}</span>
          </div>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">{SUMMARY[result.label]}</p>
        </div>
      </div>
      <OutcomeCounts result={result} />

      <div>
        <h3 className="mb-2 text-sm font-semibold">Match explanation</h3>
        <ul className="divide-y rounded-xl border">
          {checks.map((c) => (
            <li key={c.id} className="grid gap-2 p-4 md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)_auto] md:items-start md:gap-4">
              <div>
                <p className="text-[13.5px] font-medium">{c.requirementLabel}</p>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  {c.mandatory ? "Mandatory" : "Optional"} · tender document page {c.sourcePage}
                </p>
              </div>
              <div className="text-[13px]">
                <p className="text-foreground">{c.companyEvidence}</p>
                <p className="mt-0.5 text-muted-foreground">{c.explanation}</p>
              </div>
              <div className="md:text-right">
                <OutcomeBadge outcome={c.outcome} />
              </div>
            </li>
          ))}
        </ul>
      </div>

      <Alert variant="neutral">
        <Info aria-hidden />
        <div className="space-y-1">
          <p>
            <strong className="font-medium">Preliminary result.</strong> It compares your company profile with the administrator-reviewed requirements only. Missing information is never treated as a failure. Always confirm eligibility against the official tender document.
          </p>
          <p>TenderIQ does not submit bids. Bids are submitted by your company on the e-GP portal.</p>
        </div>
      </Alert>
      <DemoNotice>This result was calculated in your browser from demo requirements and demo profile data. The real check runs on the TenderIQ backend.</DemoNotice>
    </div>
  );
}
