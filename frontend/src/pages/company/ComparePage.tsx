import { Columns3, X } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { formatLakhCrore } from "@/components/award/format";
import { ClosingIn } from "@/components/common/ClosingIn";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { MatchLabelBadge, RequirementSetBadge, TenderStatusBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Badge } from "@/components/ui/badge";
import { ButtonLink } from "@/components/ui/button-link";
import { Card } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { removeCompare, useCompareList } from "@/lib/compare";
import { paths } from "@/routes/paths";
import { awardService, matchService, tenderService, trackingService } from "@/services";
import { TRACKING_STATUS_LABELS } from "@/types/tracking";

async function loadOne(id: string) {
  const [tender, result, insights, checklist] = await Promise.all([
    tenderService.get(id),
    matchService.getResult(id).catch(() => null),
    awardService.tenderInsights(id).catch(() => null),
    trackingService.getChecklist(id).catch(() => null),
  ]);
  return { tender, result, insights, checklist };
}

type Row = Awaited<ReturnType<typeof loadOne>>;

export default function ComparePage() {
  const ids = useCompareList();
  const data = useAsync(() => Promise.all(ids.map(loadOne)), [ids.join(",")]);

  return (
    <>
      <PageHeader title="Compare tenders" description="Up to three tenders side by side. Add tenders with the Compare button on a tender page." />
      {ids.length === 0 ? (
        <EmptyState
          icon={Columns3}
          title="No tenders to compare yet"
          description="Open a tender and press “Compare” to add it here (up to three)."
          action={<ButtonLink to={paths.company.tenders} size="sm">Find tenders</ButtonLink>}
        />
      ) : data.error ? (
        <ErrorState message={data.error} onRetry={data.reload} />
      ) : !data.data ? (
        <LoadingRows rows={8} />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse text-[13px]">
            <thead>
              <tr className="border-b bg-sage-25 align-top">
                <th className="w-44 px-4 py-3 text-left text-xs font-medium text-muted-foreground">Tender</th>
                {data.data.map((r) => (
                  <th key={r.tender.id} className="px-4 py-3 text-left font-medium">
                    <div className="flex items-start justify-between gap-2">
                      <Link to={paths.company.tender(r.tender.id)} className="line-clamp-3 hover:text-primary hover:underline">
                        {r.tender.title}
                      </Link>
                      <button type="button" onClick={() => removeCompare(r.tender.id)} className="rounded p-0.5 text-muted-foreground hover:bg-sage-100" aria-label="Remove from comparison">
                        <X className="size-4" />
                      </button>
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <CompareRow label="e-GP tender ID" rows={data.data} cell={(r) => r.tender.egpTenderId} />
              <CompareRow label="Procuring entity" rows={data.data} cell={(r) => r.tender.organization} />
              <CompareRow label="Domain" rows={data.data} cell={(r) => <Badge variant="info">{primaryDomain(r.tender) ?? "—"}</Badge>} />
              <CompareRow label="Status" rows={data.data} cell={(r) => <TenderStatusBadge status={r.tender.status} />} />
              <CompareRow label="Closing" rows={data.data} cell={(r) => <ClosingIn closingAt={r.tender.closingAt} className="text-[13px]" />} />
              <CompareRow label="Procurement method" rows={data.data} cell={(r) => r.tender.procurementMethod} />
              <CompareRow label="Requirements" rows={data.data} cell={(r) => <RequirementSetBadge status={r.tender.requirementSetStatus} />} />
              <CompareRow label="Your eligibility" rows={data.data} cell={(r) => (r.result ? <MatchLabelBadge label={r.result.label} /> : <span className="text-muted-foreground">Not checked</span>)} />
              <CompareRow
                label="Typical contract value (similar past awards)"
                rows={data.data}
                cell={(r) =>
                  r.insights?.typicalValue ? (
                    <span>
                      {formatLakhCrore(r.insights.typicalValue.median)}
                      <span className="block text-xs text-muted-foreground">
                        middle half {formatLakhCrore(r.insights.typicalValue.p25)} – {formatLakhCrore(r.insights.typicalValue.p75)}
                      </span>
                    </span>
                  ) : (
                    <span className="text-muted-foreground">Not enough awards</span>
                  )
                }
              />
              <CompareRow label="Most frequent winner" rows={data.data} cell={(r) => r.insights?.frequentWinners[0]?.name ?? <span className="text-muted-foreground">—</span>} />
              <CompareRow
                label="Your bid preparation"
                rows={data.data}
                cell={(r) =>
                  r.checklist ? (
                    <span>
                      {r.checklist.done} of {r.checklist.total} steps
                      {r.checklist.trackingStatus && <span className="block text-xs text-muted-foreground">{TRACKING_STATUS_LABELS[r.checklist.trackingStatus]}</span>}
                    </span>
                  ) : (
                    "—"
                  )
                }
              />
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}

function CompareRow({ label, rows, cell }: { label: string; rows: Row[]; cell: (r: Row) => ReactNode }) {
  return (
    <tr className="border-b align-top last:border-0">
      <th scope="row" className="px-4 py-3 text-left text-xs font-medium text-muted-foreground">
        {label}
      </th>
      {rows.map((r) => (
        <td key={r.tender.id} className="px-4 py-3">
          {cell(r)}
        </td>
      ))}
    </tr>
  );
}
