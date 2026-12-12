import { BadgeCheck, CircleAlert, Clock, ShieldX } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { cn } from "@/lib/utils";
import { paths } from "@/routes/paths";
import { companyService } from "@/services";
import type { CompanyVerification, DocumentReviewStatus } from "@/types/company";

const STATE_TEXT: Record<string, string> = { missing: "Not uploaded", pending: "Waiting for review", approved: "Approved", rejected: "Rejected" };

export function ReviewBadge({ status }: { status?: DocumentReviewStatus | "missing" }) {
  if (!status) return null;
  const variant = status === "approved" ? "success" : status === "rejected" ? "danger" : status === "pending" ? "warning" : "neutral";
  return <Badge variant={variant}>{STATE_TEXT[status]}</Badge>;
}

/** Banner for company pages: what is still needed before an administrator verifies the company. */
export function VerificationBanner({ verification, showLink = true }: { verification?: CompanyVerification; showLink?: boolean }) {
  if (!verification || verification.status === "verified") return null;
  const tone =
    verification.status === "rejected"
      ? { box: "border-red-200 bg-red-50/60", icon: ShieldX, iconClass: "text-destructive", title: "A document was rejected" }
      : verification.status === "pending"
        ? { box: "border-softblue-200 bg-softblue-50/60", icon: Clock, iconClass: "text-softblue-500", title: "Waiting for the administrator's review" }
        : { box: "border-amber-300 bg-amber-50/60", icon: CircleAlert, iconClass: "text-amber-600", title: "Verify your company" };
  const Icon = tone.icon;
  return (
    <Card className={cn(tone.box)}>
      <CardContent className="pt-5">
        <div className="flex items-start gap-3">
          <Icon className={cn("mt-0.5 size-5 shrink-0", tone.iconClass)} aria-hidden />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-medium">{tone.title}</p>
            <p className="mt-0.5 text-[13px] text-muted-foreground">{verification.message}</p>
            <ul className="mt-3 space-y-1.5">
              {verification.required.map((r) => (
                <li key={r.purpose} className="flex flex-wrap items-center gap-2 text-[13px]">
                  <span className="font-medium">{r.label}</span>
                  <ReviewBadge status={r.state} />
                  {r.note && <span className="text-xs text-destructive">{r.note}</span>}
                </li>
              ))}
            </ul>
            {showLink && (
              <Link to={paths.company.documents} className="mt-3 inline-block text-[13px] font-medium text-primary hover:underline">
                Go to Documents
              </Link>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

/** Loads the profile and shows the banner (for pages that do not load the profile themselves). */
export function VerificationBannerAuto({ showLink = true }: { showLink?: boolean }) {
  const profile = useAsync(() => companyService.getProfile(), []);
  return <VerificationBanner verification={profile.data?.verification} showLink={showLink} />;
}

export function VerifiedBadge({ verification }: { verification?: CompanyVerification }) {
  if (verification?.status !== "verified") return null;
  return (
    <span className="inline-flex items-center gap-1 text-xs font-medium text-primary">
      <BadgeCheck className="size-3.5" aria-hidden /> Verified company
    </span>
  );
}
