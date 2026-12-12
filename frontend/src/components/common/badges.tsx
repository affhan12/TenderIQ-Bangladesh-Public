import { CircleCheck, CircleDashed, CircleHelp, CircleX, Clock3, FileSearch, Lock, ShieldCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { CheckOutcome, MatchLabel } from "@/types/match";
import type { ReviewStatus } from "@/types/requirement";
import type { DomainSource, RequirementSetStatus, TenderStatus } from "@/types/tender";
import { TRACKING_STATUS_LABELS, type TrackingStatus } from "@/types/tracking";

export const MATCH_LABEL_TEXT: Record<MatchLabel, string> = {
  relevant: "Relevant",
  possibly_relevant: "Possibly Relevant",
  not_eligible: "Not Eligible",
};

export function MatchLabelBadge({ label, preliminary = true }: { label: MatchLabel; preliminary?: boolean }) {
  const variant = label === "relevant" ? "success" : label === "possibly_relevant" ? "info" : "danger";
  return (
    <Badge variant={variant}>
      {MATCH_LABEL_TEXT[label]}
      {preliminary && label === "not_eligible" && <span className="font-normal">(preliminary)</span>}
    </Badge>
  );
}

export const OUTCOME_META: Record<CheckOutcome, { text: string; icon: typeof CircleCheck; variant: "success" | "danger" | "neutral" | "warning"; help: string }> = {
  pass: { text: "Pass", icon: CircleCheck, variant: "success", help: "Meets the requirement with supporting evidence." },
  fail: { text: "Fail", icon: CircleX, variant: "danger", help: "Does not meet the requirement based on the profile data." },
  missing: { text: "Missing", icon: CircleHelp, variant: "neutral", help: "Information is not in the profile. Missing is never treated as a failure." },
  unverified: { text: "Unverified", icon: CircleDashed, variant: "warning", help: "Meets it on self-reported data; upload proof to support it." },
};

export function OutcomeBadge({ outcome }: { outcome: CheckOutcome }) {
  const m = OUTCOME_META[outcome];
  const Icon = m.icon;
  return (
    <Badge variant={m.variant} title={m.help}>
      <Icon aria-hidden /> {m.text}
    </Badge>
  );
}

export function TenderStatusBadge({ status }: { status: TenderStatus }) {
  return status === "open" ? (
    <Badge variant="success">
      <span className="size-1.5 rounded-full bg-emerald-500" aria-hidden /> Open
    </Badge>
  ) : (
    <Badge variant="neutral">
      <Lock aria-hidden /> Closed
    </Badge>
  );
}

const REQ_SET: Record<RequirementSetStatus, { text: string; variant: "neutral" | "info" | "warning" | "success"; icon: typeof Clock3 }> = {
  no_document: { text: "No PDF yet", variant: "neutral", icon: CircleDashed },
  extracting: { text: "Extracting", variant: "info", icon: FileSearch },
  pending_review: { text: "Review pending", variant: "warning", icon: Clock3 },
  complete: { text: "Requirements reviewed", variant: "success", icon: ShieldCheck },
};

export function RequirementSetBadge({ status }: { status: RequirementSetStatus }) {
  const m = REQ_SET[status];
  const Icon = m.icon;
  return (
    <Badge variant={m.variant}>
      <Icon aria-hidden /> {m.text}
    </Badge>
  );
}

const REVIEW: Record<ReviewStatus, { text: string; variant: "warning" | "success" | "info" | "danger" }> = {
  proposed: { text: "Proposed", variant: "warning" },
  approved: { text: "Approved", variant: "success" },
  edited: { text: "Edited & approved", variant: "info" },
  rejected: { text: "Rejected", variant: "danger" },
};

export function ReviewStatusBadge({ status }: { status: ReviewStatus }) {
  return <Badge variant={REVIEW[status].variant}>{REVIEW[status].text}</Badge>;
}

export function TrackingStatusBadge({ status }: { status: TrackingStatus }) {
  const variant = status === "won" ? "success" : status === "lost" ? "danger" : status === "saved" ? "neutral" : "info";
  return <Badge variant={variant}>{TRACKING_STATUS_LABELS[status]}</Badge>;
}

const SOURCE_TEXT: Record<DomainSource, string> = { portal: "e-GP category", rule: "Keyword rule", model: "ML suggestion", admin: "Set by admin" };

export function DomainSourceTag({ source }: { source: DomainSource }) {
  return <span className="text-[11px] text-muted-foreground">{SOURCE_TEXT[source]}</span>;
}
