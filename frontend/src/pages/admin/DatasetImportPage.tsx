import { CircleCheckBig, Database, FileSpreadsheet, RotateCcw, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { DemoNotice } from "@/components/common/DemoNotice";
import { FileDropzone } from "@/components/common/FileDropzone";
import { PageHeader } from "@/components/common/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useToast } from "@/components/ui/toast";
import { parseCsv } from "@/lib/csv";
import { formatBytes, formatNumber } from "@/lib/format";
import { adminService, isDemoMode } from "@/services";
import { errorMessage } from "@/services/http";
import { REQUIRED_CSV_COLUMNS, type CsvImportPreview, type CsvImportResult } from "@/types/admin";

const MAX_BYTES = 50 * 1024 * 1024;
const DATE_RE = /^\d{2}-[A-Za-z]{3}-\d{4} \d{2}:\d{2},?$/;

/** Validates the CSV in the browser before anything is sent. */
async function buildPreview(file: File): Promise<CsvImportPreview> {
  const rows = parseCsv(await file.text());
  const header = (rows[0] ?? []).map((h) => h.trim());
  const missingColumns = REQUIRED_CSV_COLUMNS.filter((c) => !header.includes(c));
  const idx = (c: string) => header.indexOf(c);
  const body = rows.slice(1);
  const invalidRows: { row: number; reason: string }[] = [];
  const seen = new Set<string>();
  let duplicates = 0;
  let valid = 0;

  if (missingColumns.length === 0) {
    body.forEach((r, i) => {
      const line = i + 2;
      const id = r[idx("tender_id")]?.trim() ?? "";
      const reason = !/^\d{3,9}$/.test(id)
        ? "tender_id must be a 3–9 digit number"
        : !r[idx("tender_title")]?.trim()
          ? "tender_title is empty"
          : !DATE_RE.test(r[idx("publication_date")]?.trim() ?? "")
            ? "publication_date is not DD-Mon-YYYY HH:MM"
            : !DATE_RE.test(r[idx("closing_date")]?.trim() ?? "")
              ? "closing_date is not DD-Mon-YYYY HH:MM"
              : null;
      if (reason) {
        invalidRows.push({ row: line, reason });
        return;
      }
      valid++;
      if (seen.has(id)) duplicates++;
      seen.add(id);
    });
  }

  const sample = body.slice(0, 5).map((r) => Object.fromEntries(header.map((h, i) => [h, r[i] ?? ""])));
  return { fileName: file.name, totalRows: body.length, validRows: valid, duplicateIdsInFile: duplicates, invalidRows, missingColumns, sample };
}

export default function DatasetImportPage() {
  const { toast } = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<CsvImportPreview | null>(null);
  const [parsing, setParsing] = useState(false);
  const [fileError, setFileError] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const [result, setResult] = useState<CsvImportResult | null>(null);

  const choose = async (f: File) => {
    setFile(f);
    setFileError(null);
    setResult(null);
    setParsing(true);
    try {
      setPreview(await buildPreview(f));
    } catch (err) {
      setFileError(`Could not read the CSV: ${errorMessage(err)}`);
      setPreview(null);
    } finally {
      setParsing(false);
    }
  };

  const reset = () => {
    setFile(null);
    setPreview(null);
    setResult(null);
    setFileError(null);
  };

  const runImport = async () => {
    if (!file || !preview) return;
    setImporting(true);
    try {
      const r = await adminService.importCsv(file, preview);
      setResult(r);
      toast({ tone: "success", title: isDemoMode ? "CSV validated (demo)" : "Import finished", description: `${r.inserted} new · ${r.updated} updated · ${r.skipped} skipped` });
    } catch (err) {
      toast({ tone: "error", title: "Import failed", description: errorMessage(err) });
    } finally {
      setImporting(false);
    }
  };

  const blocked = !preview || preview.missingColumns.length > 0 || preview.validRows === 0;
  const columns = preview?.sample[0] ? Object.keys(preview.sample[0]).filter((c) => (REQUIRED_CSV_COLUMNS as readonly string[]).includes(c)) : [];

  return (
    <>
      <PageHeader
        title="e-GP Dataset Import"
        description="Import the existing e-GP tender dataset (CSV). Tenders are matched on their e-GP tender ID, so re-importing updates records instead of creating duplicates."
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,420px)_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="size-4 text-primary" aria-hidden /> 1. Choose CSV file
            </CardTitle>
            <CardDescription>Same columns as tender_list_bangladesh.csv</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {file ? (
              <div className="flex items-center gap-3 rounded-lg border bg-sage-25 px-3 py-2.5">
                <FileSpreadsheet className="size-5 shrink-0 text-primary" aria-hidden />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium">{file.name}</p>
                  <p className="text-xs text-muted-foreground">{formatBytes(file.size)}</p>
                </div>
                <Button variant="ghost" size="sm" onClick={reset}>
                  Change
                </Button>
              </div>
            ) : (
              <FileDropzone accept=".csv,text/csv" extensions={[".csv"]} maxBytes={MAX_BYTES} hint="CSV · max 50 MB" onFile={choose} onError={setFileError} />
            )}
            {fileError && <Alert variant="danger">{fileError}</Alert>}
            <div>
              <p className="mb-1.5 text-xs font-medium text-muted-foreground">Required columns</p>
              <div className="flex flex-wrap gap-1.5">
                {REQUIRED_CSV_COLUMNS.map((c) => (
                  <code key={c} className={`rounded px-1.5 py-0.5 text-[11.5px] ${preview?.missingColumns.includes(c) ? "bg-red-100 text-red-700" : "bg-sage-100 text-sage-700"}`}>
                    {c}
                  </code>
                ))}
              </div>
            </div>
            <p className="text-xs text-muted-foreground">The original CSV is never modified. Domain classification runs on the backend after import.</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>2. Validate and import</CardTitle>
            <CardDescription>Checked in your browser before anything is sent</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {parsing ? (
              <p className="text-sm text-muted-foreground">Reading the file…</p>
            ) : !preview ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed bg-sage-25 py-12 text-center text-sm text-muted-foreground">
                <FileSpreadsheet className="mb-2 size-6 text-sage-400" aria-hidden />
                Choose a CSV file to see the validation summary.
              </div>
            ) : (
              <>
                {preview.missingColumns.length > 0 && (
                  <Alert variant="danger">
                    <TriangleAlert aria-hidden />
                    <p>Missing required columns: {preview.missingColumns.join(", ")}. Fix the file and choose it again.</p>
                  </Alert>
                )}
                <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                  <Metric label="Rows in file" value={preview.totalRows} />
                  <Metric label="Valid rows" value={preview.validRows} tone="green" />
                  <Metric label="Duplicate IDs in file" value={preview.duplicateIdsInFile} tone={preview.duplicateIdsInFile ? "amber" : undefined} />
                  <Metric label="Invalid rows" value={preview.invalidRows.length} tone={preview.invalidRows.length ? "red" : undefined} />
                </div>
                {preview.duplicateIdsInFile > 0 && (
                  <p className="text-[13px] text-muted-foreground">Rows that repeat a tender ID are kept as title variants of one tender, not as separate tenders.</p>
                )}
                {preview.invalidRows.length > 0 && (
                  <details className="rounded-lg border px-3 py-2 text-[13px]">
                    <summary className="cursor-pointer font-medium">Invalid rows ({preview.invalidRows.length}) — they will be skipped</summary>
                    <ul className="mt-2 max-h-40 space-y-1 overflow-y-auto text-muted-foreground">
                      {preview.invalidRows.slice(0, 100).map((r) => (
                        <li key={r.row}>
                          Row {r.row}: {r.reason}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
                {columns.length > 0 && (
                  <div>
                    <p className="mb-2 text-xs font-medium text-muted-foreground">First {preview.sample.length} rows</p>
                    <div className="rounded-lg border">
                      <Table className="text-xs">
                        <TableHeader>
                          <TableRow className="hover:bg-transparent">
                            {columns.map((c) => (
                              <TableHead key={c} className="normal-case">
                                {c}
                              </TableHead>
                            ))}
                          </TableRow>
                        </TableHeader>
                        <TableBody>
                          {preview.sample.map((row, i) => (
                            <TableRow key={i}>
                              {columns.map((c) => (
                                <TableCell key={c} className="max-w-56 truncate py-2" title={row[c]}>
                                  {row[c]}
                                </TableCell>
                              ))}
                            </TableRow>
                          ))}
                        </TableBody>
                      </Table>
                    </div>
                  </div>
                )}
                {result && (
                  <Alert variant="success">
                    <CircleCheckBig aria-hidden />
                    <div>
                      <p className="font-medium">{isDemoMode ? "Validation finished (demo mode)" : "Import finished"}</p>
                      <p className="mt-0.5">
                        {formatNumber(result.inserted)} new · {formatNumber(result.updated)} already in the database (updated) · {formatNumber(result.skipped)} skipped
                      </p>
                    </div>
                  </Alert>
                )}
                <DemoNotice>Demo mode validates the file and counts rows only. No tenders are added; the backend import will write them to MySQL.</DemoNotice>
              </>
            )}
          </CardContent>
          <CardFooter className="justify-end">
            {result ? (
              <Button variant="outline" onClick={reset}>
                <RotateCcw /> Import another file
              </Button>
            ) : (
              <>
                {preview && (
                  <Badge variant={blocked ? "danger" : "success"} className="mr-auto">
                    {blocked ? "Cannot import" : "Ready to import"}
                  </Badge>
                )}
                <Button onClick={runImport} disabled={blocked} loading={importing}>
                  Import {preview ? formatNumber(preview.validRows) : ""} rows
                </Button>
              </>
            )}
          </CardFooter>
        </Card>
      </div>
    </>
  );
}

function Metric({ label, value, tone }: { label: string; value: number; tone?: "green" | "amber" | "red" }) {
  const color = tone === "green" ? "text-emerald-700" : tone === "amber" ? "text-amber-700" : tone === "red" ? "text-red-700" : "text-foreground";
  return (
    <div className="rounded-lg border bg-sage-25 px-3 py-2.5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={`text-xl font-semibold tabular-nums ${color}`}>{formatNumber(value)}</p>
    </div>
  );
}
