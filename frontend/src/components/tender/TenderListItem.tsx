import { Building, ChevronRight } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { RequirementSetBadge, TenderStatusBadge } from "@/components/common/badges";
import { Badge } from "@/components/ui/badge";
import { paths } from "@/routes/paths";
import { MATCHING_DOMAINS, type Tender } from "@/types/tender";

export function primaryDomain(t: Pick<Tender, "domains">) {
  return (t.domains.find((d) => d.source === "admin") ?? t.domains.find((d) => d.source === "portal") ?? t.domains[0])?.domain;
}

export function TenderListItem({ tender, actions }: { tender: Tender; actions?: ReactNode }) {
  const domain = primaryDomain(tender);
  const inScope = domain ? MATCHING_DOMAINS.includes(domain) : false;
  return (
    <article className="group flex flex-col gap-3 rounded-xl border bg-card p-4 shadow-card transition-[border-color,box-shadow] hover:border-sage-300 hover:shadow-pop sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 flex-1">
        <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
          <Badge variant={inScope ? "info" : "neutral"}>{domain ?? "Unclassified"}</Badge>
          <TenderStatusBadge status={tender.status} />
          {inScope && <RequirementSetBadge status={tender.requirementSetStatus} />}
          <span className="text-[11px] text-muted-foreground">e-GP ID {tender.egpTenderId}</span>
        </div>
        <Link to={paths.company.tender(tender.id)} className="line-clamp-2 text-[14.5px] font-medium leading-snug text-foreground hover:text-primary">
          {tender.title}
        </Link>
        <p className="mt-1 flex items-center gap-1.5 truncate text-[12.5px] text-muted-foreground">
          <Building className="size-3.5 shrink-0" aria-hidden />
          <span className="truncate">{tender.organization}</span>
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
          <ClosingIn closingAt={tender.closingAt} />
          <span className="text-xs text-muted-foreground">{tender.procurementMethod}</span>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-2 sm:flex-col sm:items-end">
        {actions}
        <Link to={paths.company.tender(tender.id)} className="inline-flex items-center gap-1 text-[13px] font-medium text-primary hover:underline">
          View details <ChevronRight className="size-3.5" aria-hidden />
        </Link>
      </div>
    </article>
  );
}
