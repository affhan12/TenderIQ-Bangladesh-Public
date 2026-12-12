import { CircleCheckBig, ClipboardCheck, FileText, Search, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { DemoNotice } from "@/components/common/DemoNotice";
import { FileDropzone } from "@/components/common/FileDropzone";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, LoadingRows } from "@/components/common/States";
import { RequirementSetBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatBytes, formatDateTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { adminService, isDemoMode, tenderService } from "@/services";
import { errorMessage } from "@/services/http";
import type { DocumentStatus, TenderDocument } from "@/types/requirement";
import { MATCHING_DOMAINS, type Tender } from "@/types/tender";

const MAX_BYTES = 20 * 1024 * 1024;
const DOC_STATUS: Record<DocumentStatus, { text: string; variant: "neutral" | "info" | "success" | "danger" }> = {
  uploaded: { text: "Uploaded", variant: "neutral" },
  extracting: { text: "Extracting text", variant: "info" },
  extracted: { text: "Requirements proposed", variant: "success" },
  failed: { text: "Extraction failed", variant: "danger" },
};

export default function PdfUploadPage() {
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const tenderId = params.get("tender") ?? "";
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploaded, setUploaded] = useState<TenderDocument | null>(null);

  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(search.trim()), 300);
    return () => window.clearTimeout(t);
  }, [search]);

  const results = useAsync(() => tenderService.list({ q: debounced, status: "open", pageSize: 8, sort: "closing_asc" }), [debounced]);
  const tender = useAsync(() => (tenderId ? tenderService.get(tenderId) : Promise.resolve(null)), [tenderId]);
  const docs = useAsync(() => (tenderId ? adminService.listDocuments(tenderId) : Promise.resolve([] as TenderDocument[])), [tenderId]);

  const select = (t: Tender | null) => {
    setUploaded(null);
    setFile(null);
    setFileError(null);
    const next = new URLSearchParams(params);
    if (t) next.set("tender", t.id);
    else next.delete("tender");
    setParams(next, { replace: true });
  };

  const upload = async () => {
    if (!tenderId) return;
    if (!file) return setFileError("Choose the tender PDF first.");
    setUploading(true);
    try {
      const doc = await adminService.uploadTenderPdf(tenderId, file);
      setUploaded(doc);
      setFile(null);
      docs.setData((prev) => [doc, ...(prev ?? [])]);
      tender.reload();
      toast({ tone: "success", title: "Tender PDF uploaded", description: "Text extraction has been queued." });
    } catch (err) {
      toast({ tone: "error", title: "Upload failed", description: errorMessage(err) });
    } finally {
      setUploading(false);
    }
  };

  const t = tender.data;
  const domain = t ? primaryDomain(t) : undefined;

  return (
    <>
      <PageHeader title="Tender PDF Upload" description="Attach the official tender document to a tender. The background worker extracts its text and proposes eligibility requirements for your review." />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle>1. Select tender</CardTitle>
            <CardDescription>Search open tenders by title, organisation or e-GP ID</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {t ? (
              <div className="rounded-lg border bg-sage-25 p-3">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="mb-1 flex flex-wrap gap-1.5">
                      <Badge variant={domain && MATCHING_DOMAINS.includes(domain) ? "info" : "neutral"}>{domain}</Badge>
                      <RequirementSetBadge status={t.requirementSetStatus} />
                    </div>
                    <p className="text-[13.5px] font-medium leading-snug">{t.title}</p>
                    <p className="mt-0.5 text-xs text-muted-foreground">e-GP {t.egpTenderId} · {t.organization}</p>
                    <ClosingIn closingAt={t.closingAt} />
                  </div>
                  <Button variant="ghost" size="icon-sm" onClick={() => select(null)} aria-label="Change tender">
                    <X />
                  </Button>
                </div>
              </div>
            ) : (
              <>
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-sage-500" aria-hidden />
                  <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="e.g. ERP, software, 1365954" className="pl-9" aria-label="Search tenders" />
                </div>
                {results.loading ? (
                  <LoadingRows rows={4} />
                ) : (results.data?.items ?? []).length === 0 ? (
                  <EmptyState title="No open tenders found" className="py-8" />
                ) : (
                  <ul className="divide-y rounded-lg border">
                    {results.data!.items.map((r) => (
                      <li key={r.id}>
                        <button type="button" onClick={() => select(r)} className="w-full px-3 py-2.5 text-left hover:bg-sage-25">
                          <p className="line-clamp-1 text-[13px] font-medium">{r.title}</p>
                          <p className="text-xs text-muted-foreground">
                            e-GP {r.egpTenderId} · {primaryDomain(r)}
                          </p>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
            {t && domain && !MATCHING_DOMAINS.includes(domain) && (
              <Alert variant="warning">
                <p>This tender has no domain yet. Its requirements can be reviewed, but eligibility checks start only after an administrator sets a domain in Tender Management.</p>
              </Alert>
            )}
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>2. Upload tender PDF</CardTitle>
              <CardDescription>Text-based PDF, up to 20 MB. Scanned PDFs (OCR) are future work.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!t ? (
                <p className="rounded-lg border border-dashed bg-sage-25 px-4 py-8 text-center text-sm text-muted-foreground">Select a tender first.</p>
              ) : (
                <>
                  {file ? (
                    <div className="flex items-center gap-3 rounded-lg border bg-sage-25 px-3 py-2.5">
                      <FileText className="size-5 shrink-0 text-red-500" aria-hidden />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[13px] font-medium">{file.name}</p>
                        <p className="text-xs text-muted-foreground">{formatBytes(file.size)}</p>
                      </div>
                      <Button variant="ghost" size="icon-sm" onClick={() => setFile(null)} aria-label="Remove selected file">
                        <X />
                      </Button>
                    </div>
                  ) : (
                    <FileDropzone
                      accept=".pdf,application/pdf"
                      extensions={[".pdf"]}
                      maxBytes={MAX_BYTES}
                      hint="PDF only · max 20 MB"
                      onFile={(f) => {
                        setFile(f);
                        setFileError(null);
                      }}
                      onError={setFileError}
                    />
                  )}
                  {fileError && <p className="text-xs text-destructive">{fileError}</p>}
                  <Button className="w-full" onClick={upload} loading={uploading} disabled={!file}>
                    Upload and start extraction
                  </Button>
                  {uploaded && (
                    <Alert variant="success">
                      <CircleCheckBig aria-hidden />
                      <div>
                        <p className="font-medium">Uploaded as version {uploaded.versionNo}</p>
                        <p className="mt-0.5">
                          {isDemoMode
                            ? "Demo mode does not extract text in the browser, so this document stays in “Extracting text”. With the backend, proposed requirements appear in Requirement Review."
                            : "Proposed requirements will appear in Requirement Review when extraction finishes."}
                        </p>
                      </div>
                    </Alert>
                  )}
                </>
              )}
            </CardContent>
          </Card>

          {t && (
            <Card>
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>Documents for this tender</CardTitle>
                  <CardDescription>Each upload is kept as a new version</CardDescription>
                </div>
                <ButtonLink to={paths.admin.review(t.id)} variant="outline" size="sm">
                  <ClipboardCheck /> Review requirements
                </ButtonLink>
              </CardHeader>
              <CardContent>
                {docs.loading ? (
                  <LoadingRows rows={2} />
                ) : (docs.data ?? []).length === 0 ? (
                  <p className="text-sm text-muted-foreground">No documents uploaded yet.</p>
                ) : (
                  <ul className="divide-y rounded-lg border">
                    {docs.data!.map((d) => (
                      <li key={d.id} className="flex flex-col gap-1 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0">
                          <p className="truncate text-[13px] font-medium">
                            v{d.versionNo} · {d.fileName}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            {formatBytes(d.sizeBytes)} · {formatDateTime(d.uploadedAt)}
                          </p>
                        </div>
                        <Badge variant={DOC_STATUS[d.status].variant}>{DOC_STATUS[d.status].text}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          )}
          <DemoNotice>In demo mode only the file name and size are recorded; nothing is uploaded or extracted.</DemoNotice>
        </div>
      </div>
    </>
  );
}
