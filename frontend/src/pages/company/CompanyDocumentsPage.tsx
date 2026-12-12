import { FileText, Lock, Trash2, Upload, X } from "lucide-react";
import { useState } from "react";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DemoNotice } from "@/components/common/DemoNotice";
import { FileDropzone } from "@/components/common/FileDropzone";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormField } from "@/components/ui/form-field";
import { Select } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { formatBytes, formatDateTime } from "@/lib/format";
import { companyService } from "@/services";
import { errorMessage } from "@/services/http";
import { FILE_PURPOSE_LABELS, type CompanyFile, type FilePurpose } from "@/types/company";
import { ReviewBadge, VerificationBannerAuto } from "@/components/company/VerificationStatus";

const MAX_BYTES = 10 * 1024 * 1024;
const EXTENSIONS = [".pdf", ".jpg", ".jpeg", ".png"];

export default function CompanyDocumentsPage() {
  const { toast } = useToast();
  const files = useAsync(() => companyService.listFiles());
  const [purpose, setPurpose] = useState<FilePurpose | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [errors, setErrors] = useState<{ purpose?: string; file?: string }>({});
  const [uploading, setUploading] = useState(false);
  const [toDelete, setToDelete] = useState<CompanyFile | null>(null);
  const [deleting, setDeleting] = useState(false);

  const upload = async () => {
    const next = { purpose: purpose ? undefined : "Choose what this document is.", file: file ? undefined : "Choose a file to upload." };
    setErrors(next);
    if (next.purpose || next.file || !file || !purpose) return;
    setUploading(true);
    try {
      const created = await companyService.uploadFile(file, purpose);
      files.setData((prev) => [created, ...(prev ?? [])]);
      setFile(null);
      setPurpose("");
      toast({ tone: "success", title: "Document uploaded", description: created.fileName });
    } catch (err) {
      toast({ tone: "error", title: "Upload failed", description: errorMessage(err) });
    } finally {
      setUploading(false);
    }
  };

  const remove = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await companyService.deleteFile(toDelete.id);
      files.setData((prev) => (prev ?? []).filter((f) => f.id !== toDelete.id));
      toast({ tone: "success", title: "Document deleted" });
      setToDelete(null);
    } catch (err) {
      toast({ tone: "error", title: "Could not delete document", description: errorMessage(err) });
    } finally {
      setDeleting(false);
    }
  };

  return (
    <>
      <PageHeader title="Company Documents" description="Upload supporting documents such as licence copies, certificates and audited statements. They support the information in your company profile." />
      <div className="mb-6">
        <VerificationBannerAuto key={(files.data ?? []).length} showLink={false} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,380px)_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Upload className="size-4 text-primary" aria-hidden /> Upload a document
            </CardTitle>
            <CardDescription>PDF, JPG or PNG, up to 10 MB</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <FormField label="Document type" error={errors.purpose} required>
              <Select value={purpose} onChange={(e) => setPurpose(e.target.value as FilePurpose)}>
                <option value="">Select…</option>
                {Object.entries(FILE_PURPOSE_LABELS).map(([v, l]) => (
                  <option key={v} value={v}>
                    {l}
                  </option>
                ))}
              </Select>
            </FormField>
            {file ? (
              <div className="flex items-center gap-3 rounded-lg border bg-sage-25 px-3 py-2.5">
                <FileText className="size-5 shrink-0 text-softblue-500" aria-hidden />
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
                accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                extensions={EXTENSIONS}
                maxBytes={MAX_BYTES}
                hint="PDF, JPG or PNG · max 10 MB"
                onFile={(f) => {
                  setFile(f);
                  setErrors((e) => ({ ...e, file: undefined }));
                }}
                onError={(m) => setErrors((e) => ({ ...e, file: m }))}
              />
            )}
            {errors.file && <p className="text-xs text-destructive">{errors.file}</p>}
            <Button className="w-full" onClick={upload} loading={uploading}>
              Upload document
            </Button>
            <p className="flex items-start gap-2 text-xs text-muted-foreground">
              <Lock className="mt-0.5 size-3.5 shrink-0" aria-hidden /> Documents are stored privately and are visible only to your company and TenderIQ administrators.
            </p>
            <DemoNotice>In demo mode only the file name and size are recorded; the file itself is not uploaded anywhere.</DemoNotice>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Uploaded documents</CardTitle>
            <CardDescription>The administrator reviews trade licence, TIN and VAT copies. Trade licence and TIN must be approved to verify your company.</CardDescription>
          </CardHeader>
          <CardContent className="px-0 pb-0">
            {files.error ? (
              <div className="px-5 pb-5">
                <ErrorState message={files.error} onRetry={files.reload} />
              </div>
            ) : files.loading ? (
              <LoadingRows rows={3} className="px-5 pb-5" />
            ) : (files.data ?? []).length === 0 ? (
              <div className="px-5 pb-5">
                <EmptyState icon={FileText} title="No documents yet" description="Upload your trade licence, TIN and VAT certificates first." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow className="hover:bg-transparent">
                    <TableHead>File</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Uploaded</TableHead>
                    <TableHead>Review</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {files.data!.map((f) => (
                    <TableRow key={f.id}>
                      <TableCell>
                        <div className="flex items-center gap-2.5">
                          <FileText className="size-4 shrink-0 text-softblue-500" aria-hidden />
                          <div className="min-w-0">
                            <p className="max-w-56 truncate font-medium">{f.fileName}</p>
                            <p className="text-xs text-muted-foreground">{formatBytes(f.sizeBytes)}</p>
                          </div>
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="neutral">{FILE_PURPOSE_LABELS[f.filePurpose]}</Badge>
                      </TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{formatDateTime(f.uploadedAt)}</TableCell>
                      <TableCell>
                        {["trade_licence", "tax_certificate", "vat_registration"].includes(f.filePurpose) ? (
                          <div className="space-y-1">
                            <ReviewBadge status={f.reviewStatus} />
                            {f.reviewNote && <p className="max-w-56 text-xs text-destructive">{f.reviewNote}</p>}
                          </div>
                        ) : (
                          <span className="text-xs text-muted-foreground">Not reviewed</span>
                        )}
                      </TableCell>
                      <TableCell className="text-right">
                        <Button variant="ghost" size="icon-sm" onClick={() => setToDelete(f)} aria-label={`Delete ${f.fileName}`}>
                          <Trash2 className="text-muted-foreground" />
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>

      <Alert variant="neutral" className="mt-6">
        <FileText aria-hidden />
        <p>Uploading a document does not verify it. Eligibility results label checks without supporting documents as “Unverified”.</p>
      </Alert>

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete document?"
        description={`“${toDelete?.fileName ?? ""}” will be removed. Related credentials go back to “self-reported” if no other copy remains.`}
        confirmLabel="Delete"
        destructive
        loading={deleting}
        onConfirm={remove}
        onClose={() => setToDelete(null)}
      />
    </>
  );
}
