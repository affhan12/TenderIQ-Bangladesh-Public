import { Bookmark, BookmarkCheck, FilterX, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { DemoNotice } from "@/components/common/DemoNotice";
import { PageHeader } from "@/components/common/PageHeader";
import { Pagination } from "@/components/common/Pagination";
import { EmptyState, ErrorState, LoadingRows } from "@/components/common/States";
import { TenderListItem } from "@/components/tender/TenderListItem";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { useToast } from "@/components/ui/toast";
import { useAsync } from "@/hooks/useAsync";
import { tenderService, trackingService } from "@/services";
import { errorMessage } from "@/services/http";
import { DOMAINS, type Domain, type TenderQuery, type TenderSort, type TenderStatus } from "@/types/tender";

const PAGE_SIZE = 10;
const SORTS: { value: TenderSort; label: string }[] = [
  { value: "closing_asc", label: "Closing soonest" },
  { value: "closing_desc", label: "Closing latest" },
  { value: "published_desc", label: "Newest published" },
  { value: "title_asc", label: "Title A–Z" },
];

export default function TenderDiscoveryPage() {
  const { toast } = useToast();
  const [params, setParams] = useSearchParams();
  const [showFilters, setShowFilters] = useState(false);

  const statusParam = params.get("status") ?? "open";
  const query: TenderQuery = useMemo(
    () => ({
      q: params.get("q") ?? "",
      domain: (params.get("domain") ?? "") as Domain | "",
      procurementMethod: params.get("method") ?? "",
      organization: params.get("org") ?? "",
      status: (statusParam === "all" ? "" : statusParam) as TenderStatus | "",
      closingFrom: params.get("from") ?? "",
      closingTo: params.get("to") ?? "",
      sort: (params.get("sort") ?? "closing_asc") as TenderSort,
      page: Number(params.get("page") ?? 1) || 1,
      pageSize: PAGE_SIZE,
    }),
    [params, statusParam],
  );

  const [text, setText] = useState(query.q ?? "");
  useEffect(() => setText(query.q ?? ""), [query.q]);

  const update = (patch: Record<string, string>, resetPage = true) => {
    const next = new URLSearchParams(params);
    Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
    if (resetPage) next.delete("page");
    setParams(next, { replace: true });
  };

  // Debounce free-text search.
  useEffect(() => {
    if (text === (query.q ?? "")) return;
    const t = window.setTimeout(() => update({ q: text.trim() }), 350);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  const list = useAsync(() => tenderService.list(query), [JSON.stringify(query)]);
  const facets = useAsync(() => tenderService.facets());
  const tracked = useAsync(() => trackingService.list());
  const [saving, setSaving] = useState<string | null>(null);

  const savedIds = new Set((tracked.data ?? []).map((t) => t.tenderId));
  const activeFilters = ["domain", "method", "org", "from", "to"].filter((k) => params.get(k)).length + (statusParam !== "open" ? 1 : 0);

  const save = async (tenderId: string) => {
    setSaving(tenderId);
    try {
      const item = await trackingService.save(tenderId);
      tracked.setData((prev) => [item, ...(prev ?? [])]);
      toast({ tone: "success", title: "Tender saved", description: "Find it under Saved & Tracked." });
    } catch (err) {
      toast({ tone: "error", title: "Could not save tender", description: errorMessage(err) });
    } finally {
      setSaving(null);
    }
  };

  const clearAll = () => {
    setText("");
    setParams(new URLSearchParams(), { replace: true });
  };

  const filters = (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="f-domain">Domain</Label>
        <Select id="f-domain" value={query.domain} onChange={(e) => update({ domain: e.target.value })}>
          <option value="">All domains</option>
          {DOMAINS.map((d) => (
            <option key={d}>{d}</option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="f-method">Procurement method</Label>
        <Select id="f-method" value={query.procurementMethod} onChange={(e) => update({ method: e.target.value })}>
          <option value="">All methods</option>
          {(facets.data?.procurementMethods ?? []).map((m) => (
            <option key={m}>{m}</option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5 xl:col-span-2">
        <Label htmlFor="f-org">Organisation</Label>
        <Select id="f-org" value={query.organization} onChange={(e) => update({ org: e.target.value })}>
          <option value="">All organisations</option>
          {(facets.data?.organizations ?? []).map((o) => (
            <option key={o} value={o}>
              {o.length > 90 ? `${o.slice(0, 90)}…` : o}
            </option>
          ))}
        </Select>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="f-from">Closing from</Label>
        <Input id="f-from" type="date" value={query.closingFrom} max={query.closingTo || undefined} onChange={(e) => update({ from: e.target.value })} />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="f-to">Closing to</Label>
        <Input id="f-to" type="date" value={query.closingTo} min={query.closingFrom || undefined} onChange={(e) => update({ to: e.target.value })} />
      </div>
    </div>
  );

  return (
    <>
      <PageHeader title="Tender Discovery" description="Search e-GP tenders by keyword, domain, procurement method, organisation and closing date." />

      <Card className="mb-5 p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-sage-500" aria-hidden />
            <Input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Search by title, organisation or e-GP tender ID"
              className="h-10 pl-9"
              aria-label="Search tenders"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select value={statusParam} onChange={(e) => update({ status: e.target.value === "open" ? "" : e.target.value })} aria-label="Tender status" className="w-36">
              <option value="open">Open only</option>
              <option value="closed">Closed only</option>
              <option value="all">All statuses</option>
            </Select>
            <Select value={query.sort} onChange={(e) => update({ sort: e.target.value === "closing_asc" ? "" : e.target.value }, false)} aria-label="Sort tenders" className="w-44">
              {SORTS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>
            <Button variant={showFilters ? "secondary" : "outline"} onClick={() => setShowFilters((s) => !s)} aria-expanded={showFilters}>
              <SlidersHorizontal /> Filters
              {activeFilters > 0 && <span className="rounded-full bg-primary px-1.5 text-[11px] text-white">{activeFilters}</span>}
            </Button>
          </div>
        </div>
        {showFilters && <div className="mt-4 animate-slide-up border-t pt-4">{filters}</div>}
      </Card>

      <DemoNotice className="mb-4">
        Showing a 460-tender sample of the existing e-GP dataset. Domains are e-GP portal categories; ML-suggested domains appear once the backend is connected.
      </DemoNotice>

      {list.error ? (
        <ErrorState message={list.error} onRetry={list.reload} />
      ) : list.loading && !list.data ? (
        <LoadingRows rows={6} className="[&>div]:h-28" />
      ) : list.data && list.data.items.length === 0 ? (
        <EmptyState
          icon={FilterX}
          title="No tenders match these filters"
          description="Try a different keyword or clear some filters."
          action={
            <Button variant="outline" size="sm" onClick={clearAll}>
              Clear all filters
            </Button>
          }
        />
      ) : list.data ? (
        <div className={list.loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
          <div className="space-y-3">
            {list.data.items.map((t) => {
              const saved = savedIds.has(t.id);
              return (
                <TenderListItem
                  key={t.id}
                  tender={t}
                  actions={
                    <Button
                      variant={saved ? "secondary" : "outline"}
                      size="sm"
                      disabled={saved}
                      loading={saving === t.id}
                      onClick={() => save(t.id)}
                      aria-label={saved ? "Saved" : `Save tender ${t.egpTenderId}`}
                    >
                      {saving !== t.id && (saved ? <BookmarkCheck /> : <Bookmark />)}
                      {saved ? "Saved" : "Save"}
                    </Button>
                  }
                />
              );
            })}
          </div>
          <div className="mt-5">
            <Pagination page={list.data.page} pageSize={list.data.pageSize} total={list.data.total} onPageChange={(p) => update({ page: String(p) }, false)} />
          </div>
        </div>
      ) : null}
    </>
  );
}
