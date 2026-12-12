import { Inbox } from "lucide-react";
import { Link } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAsync } from "@/hooks/useAsync";
import { relativeTime } from "@/lib/format";
import { paths } from "@/routes/paths";
import { adminService } from "@/services";

/** Open tenders companies asked to have reviewed (or uploaded a PDF for), most requested first. */
export function ReviewRequestsCard() {
  const list = useAsync(() => adminService.reviewRequests(), []);
  if (!list.data?.length) return null;
  return (
    <Card className="mb-6 border-softblue-200">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Inbox className="size-4 text-primary" aria-hidden /> Requested by companies
        </CardTitle>
        <CardDescription>Companies asked for these tenders to be reviewed. A company-uploaded PDF is already in the review queue; otherwise upload the PDF first.</CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="divide-y">
          {list.data.map((r) => (
            <li key={r.tender.id} className="flex flex-col gap-1 py-2.5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
              <div className="min-w-0">
                <p className="truncate text-[13.5px] font-medium">
                  {r.tender.egpTenderId} · {r.tender.title}
                </p>
                <p className="text-xs text-muted-foreground">
                  {r.requests} request{r.requests === 1 ? "" : "s"} · last {relativeTime(r.latestRequestAt)}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-3 text-[13px]">
                <ClosingIn closingAt={r.tender.closingAt} />
                {r.hasDocument ? (
                  <Link to={paths.admin.review(r.tender.id)} className="font-medium text-primary hover:underline">
                    Review
                  </Link>
                ) : (
                  <>
                    <Badge variant="neutral">No PDF</Badge>
                    <Link to={paths.admin.pdfUploadFor(r.tender.id)} className="font-medium text-primary hover:underline">
                      Upload PDF
                    </Link>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
