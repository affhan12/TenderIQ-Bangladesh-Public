import { Bookmark, CalendarPlus, Info, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { ClosingIn } from "@/components/common/ClosingIn";
import { ConfirmDialog } from "@/components/common/ConfirmDialog";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { TenderStatusBadge, TrackingStatusBadge } from "@/components/common/badges";
import { primaryDomain } from "@/components/tender/TenderListItem";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Select } from "@/components/ui/select";
import { Tabs } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { relativeTime } from "@/lib/format";
import { downloadIcs, tenderEvent } from "@/lib/ics";
import { paths } from "@/routes/paths";
import { trackingService } from "@/services";
import { errorMessage } from "@/services/http";
import { TRACKING_STATUS_LABELS, TRACKING_STATUSES, type TrackedTender, type TrackingStatus } from "@/types/tracking";

type Filter = "all" | TrackingStatus;

export default function TrackedTendersPage() {
  const { toast } = useToast();
  const tracked = useAsync(() => trackingService.list());
  const [filter, setFilter] = useState<Filter>("all");
  const [busy, setBusy] = useState<string | null>(null);
  const [toRemove, setToRemove] = useState<TrackedTender | null>(null);
  const [removing, setRemoving] = useState(false);

  const items = (tracked.data ?? []).filter((x) => filter === "all" || x.status === filter);
  const count = (s: TrackingStatus) => (tracked.data ?? []).filter((x) => x.status === s).length;

  const changeStatus = async (item: TrackedTender, status: TrackingStatus) => {
    setBusy(item.id);
    try {
      const updated = await trackingService.updateStatus(item.id, status);
      tracked.setData((prev) => (prev ?? []).map((x) => (x.id === item.id ? updated : x)));
      toast({ tone: "success", title: `Status: ${TRACKING_STATUS_LABELS[status]}` });
    } catch (err) {
      toast({ tone: "error", title: "Could not update status", description: errorMessage(err) });
    } finally {
      setBusy(null);
    }
  };

  const upcoming = (tracked.data ?? []).filter((x) => x.tender.status === "open" && (x.status === "saved" || x.status === "preparing"));
  const exportDeadlines = () => {
    downloadIcs(upcoming.map((x) => tenderEvent({ ...x.tender, id: x.tenderId })), "tenderiq-deadlines.ics");
    toast({ tone: "success", title: `${upcoming.length} deadline${upcoming.length === 1 ? "" : "s"} exported`, description: "Open the file to add them to Google, Apple or Outlook calendar." });
  };

  const remove = async () => {
    if (!toRemove) return;
    setRemoving(true);
    try {
      await trackingService.remove(toRemove.id);
      tracked.setData((prev) => (prev ?? []).filter((x) => x.id !== toRemove.id));
      toast({ tone: "success", title: "Removed from tracked tenders" });
      setToRemove(null);
    } catch (err) {
      toast({ tone: "error", title: "Could not remove tender", description: errorMessage(err) });
    } finally {
      setRemoving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Saved & Tracked Tenders"
        description="Save tenders you are interested in and keep your own record of where each bid stands."
        actions={
          <Button variant="outline" onClick={exportDeadlines} disabled={!upcoming.length} title="Open tenders you have not submitted yet">
            <CalendarPlus /> Export deadlines (.ics)
          </Button>
        }
      />

      <Alert variant="info" className="mb-5">
        <Info aria-hidden />
        <p>You update these statuses yourself. TenderIQ does not submit bids — submit on the e-GP portal, then mark the tender as “Submitted”.</p>
      </Alert>

      <Tabs
        ariaLabel="Filter tracked tenders"
        className="mb-4"
        value={filter}
        onChange={setFilter}
        items={[{ value: "all" as Filter, label: "All", count: tracked.data?.length ?? 0 }, ...TRACKING_STATUSES.map((s) => ({ value: s as Filter, label: TRACKING_STATUS_LABELS[s], count: count(s) }))]}
      />

      {tracked.error ? (
        <ErrorState message={tracked.error} onRetry={tracked.reload} />
      ) : tracked.loading ? (
        <LoadingRows rows={4} className="[&>div]:h-24" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Bookmark}
          title={filter === "all" ? "No saved tenders yet" : `Nothing marked “${TRACKING_STATUS_LABELS[filter as TrackingStatus]}”`}
          description="Save tenders from Tender Discovery or a tender's details page."
          action={<ButtonLink to={paths.company.tenders} variant="outline" size="sm">Find tenders</ButtonLink>}
        />
      ) : (
        <ul className="space-y-3">
          {items.map((item) => (
            <li key={item.id} className="flex flex-col gap-4 rounded-xl border bg-card p-4 shadow-card lg:flex-row lg:items-center lg:justify-between">
              <div className="min-w-0 flex-1">
                <div className="mb-1 flex flex-wrap items-center gap-1.5">
                  <TrackingStatusBadge status={item.status} />
                  <Badge variant="neutral">{primaryDomain(item.tender)}</Badge>
                  <TenderStatusBadge status={item.tender.status} />
                </div>
                <Link to={paths.company.tender(item.tenderId)} className="line-clamp-2 text-[14px] font-medium hover:text-primary">
                  {item.tender.title}
                </Link>
                <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
                  <ClosingIn closingAt={item.tender.closingAt} />
                  <span className="text-xs text-muted-foreground">Updated {relativeTime(item.updatedAt)}</span>
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <Select
                  aria-label="Tracking status"
                  value={item.status}
                  disabled={busy === item.id}
                  onChange={(e) => changeStatus(item, e.target.value as TrackingStatus)}
                  className="w-48"
                >
                  {TRACKING_STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {TRACKING_STATUS_LABELS[s]}
                    </option>
                  ))}
                </Select>
                <Button variant="ghost" size="icon" onClick={() => setToRemove(item)} aria-label="Remove from tracked tenders">
                  <Trash2 className="text-muted-foreground" />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <DemoNotice className="mt-5">Tracked tenders are stored in this browser in demo mode.</DemoNotice>

      <ConfirmDialog
        open={toRemove !== null}
        title="Remove tracked tender?"
        description="It will be removed from your saved and tracked list. You can save it again later."
        confirmLabel="Remove"
        destructive
        loading={removing}
        onConfirm={remove}
        onClose={() => setToRemove(null)}
      />
    </>
  );
}
