/**
 * Tender details for administrators (/admin/tenders/:tenderId).
 * Read-only view of the tender plus its domain labels, import records and PDFs, with links to the
 * admin actions (edit domain, upload PDF, review requirements). No eligibility or tracking calls:
 * those belong to company accounts.
 */
import { ArrowLeft, Building, ClipboardCheck, FileText, FileUp, Pencil } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { WhoUsuallyWins } from "@/components/award/WhoUsuallyWins";
import { ClosingIn } from "@/components/common/ClosingIn";
import { PageHeader } from "@/components/common/PageHeader";
import { ErrorState, LoadingRows } from "@/components/common/States";
import { DomainSourceTag, RequirementSetBadge, TenderStatusBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { EgpTenderLink } from "@/components/tender/EgpTenderLink";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatDateTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { adminService, tenderService } from "@/services";
import { MATCHING_DOMAINS, type Tender } from "@/types/tender";
import { EditDomainDialog } from "./TenderManagementPage";


/** Extra fields the backend detail endpoint returns (absent in demo mode). */
interface SourceRecord {
  rowNumber: number;
  title: string;
  portalCategory: string;
  importBatchId: string;
  createdAt: string;
}
type AdminTender = Tender & { titleVariants?: string[]; sourceRecords?: SourceRecord[] };

export default function AdminTenderDetailsPage() {
  const { tenderId = "" } = useParams();
  const { toast } = useToast();
  const tender = useAsync(() => tenderService.get(tenderId) as Promise<AdminTender>, [tenderId]);
  const documents = useAsync(() => adminService.listDocuments(tenderId), [tenderId]);
  const [editing, setEditing] = useState(false);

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
  const variants = (t.titleVariants ?? []).filter((v) => v !== t.title);

  return (
    <>
      <BackLink />
      <PageHeader
        title={t.title.length > 140 ? `${t.title.slice(0, 140)}…` : t.title}
        eyebrow={
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant={inScope ? "info" : "neutral"}>{domain ?? "Unclassified"}</Badge>
            <TenderStatusBadge status={t.status} />
            {inScope && <RequirementSetBadge status={t.requirementSetStatus} />}
          </div>
        }
        description={
          <span className="flex items-center gap-1.5">
            <Building className="size-3.5 shrink-0" aria-hidden /> {t.organization}
          </span>
        }
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => setEditing(true)}>
              <Pencil /> Edit domain
            </Button>
            <ButtonLink to={paths.admin.pdfUploadFor(t.id)} variant="outline">
              <FileUp /> Upload PDF
            </ButtonLink>
            {inScope && (
              <ButtonLink to={paths.admin.review(t.id)}>
                <ClipboardCheck /> Review requirements
              </ButtonLink>
            )}
          </div>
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
                <Detail label="Internal ID" value={t.id} />
                <Detail label="Procurement method" value={t.procurementMethod} />
                <Detail label="Tender type" value={t.tenderType || "—"} />
                <Detail label="Published" value={formatDateTime(t.publishedAt)} />
                <Detail label="Closing" value={<ClosingIn closingAt={t.closingAt} className="text-sm" />} />
                <Detail label="Portal category" value={t.portalCategory} />
                <div className="sm:col-span-2">
                  <dt className="text-xs text-muted-foreground">Full title</dt>
                  <dd className="mt-0.5 leading-relaxed">{t.title}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          {(variants.length > 0 || (t.sourceRecords?.length ?? 0) > 0) && (
            <Card>
              <CardHeader>
                <CardTitle>Import records</CardTitle>
                <CardDescription>Every dataset row that produced this tender</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-[13px]">
                {variants.length > 0 && (
                  <div>
                    <p className="text-xs text-muted-foreground">Other title variants</p>
                    <ul className="mt-1 list-disc space-y-1 pl-5">
                      {variants.map((v) => (
                        <li key={v}>{v}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {(t.sourceRecords ?? []).map((r) => (
                  <div key={`${r.importBatchId}-${r.rowNumber}`} className="rounded-lg border px-3 py-2">
                    <p className="font-medium">
                      Import #{r.importBatchId} · row {r.rowNumber}
                    </p>
                    <p className="text-muted-foreground">
                      {r.portalCategory} · {formatDateTime(r.createdAt)}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          <WhoUsuallyWins tenderId={tenderId} />
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Domain labels</CardTitle>
              <CardDescription>Admin correction &gt; e-GP category &gt; keyword rule; ML is a suggestion</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {t.domains.length === 0 && <p className="text-[13px] text-muted-foreground">No domain label yet.</p>}
              {t.domains.map((d) => (
                <div key={`${d.source}-${d.domain}`} className="flex items-center justify-between rounded-lg border px-3 py-2">
                  <span className="text-sm font-medium">{d.domain}</span>
                  <DomainSourceTag source={d.source} />
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Tender PDFs</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-[13px]">
              {documents.loading ? (
                <LoadingRows rows={2} />
              ) : documents.error ? (
                <p className="text-red-700">{documents.error}</p>
              ) : documents.data && documents.data.length > 0 ? (
                documents.data.map((doc) => (
                  <div key={doc.id} className="flex items-start gap-2 rounded-lg border px-3 py-2">
                    <FileText className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                    <div className="min-w-0">
                      <p className="truncate font-medium">
                        v{doc.versionNo} · {doc.fileName}
                      </p>
                      <p className="text-muted-foreground">
                        {doc.status} · {formatDateTime(doc.uploadedAt)}
                      </p>
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">No PDF uploaded yet.</p>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardContent className="pt-6 text-[13px]">
              <EgpTenderLink egpTenderId={t.egpTenderId} />
            </CardContent>
          </Card>
        </div>
      </div>

      {editing && (
        <EditDomainDialog
          tender={t}
          onClose={() => setEditing(false)}
          onSaved={(updated) => {
            tender.setData({ ...t, ...updated });
            toast({ tone: "success", title: "Domain updated", description: `Tender ${updated.egpTenderId} is now ${primaryDomain(updated)}.` });
            setEditing(false);
          }}
        />
      )}
    </>
  );
}

function Detail({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 break-words font-medium">{value}</dd>
    </div>
  );
}

function BackLink() {
  return (
    <Link to={paths.admin.tenders} className="mb-4 inline-flex items-center gap-1.5 text-[13px] text-muted-foreground hover:text-foreground">
      <ArrowLeft className="size-4" aria-hidden /> Back to Tender Management
    </Link>
  );
}
