import { Info } from "lucide-react";
import { ErrorState, LoadingRows } from "@/components/common/States";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { useAsync } from "@/hooks/useAsync";
import { formatDate } from "@/lib/format";
import { awardService } from "@/services";
import type { LabelCount } from "@/types/award";
import { formatLakhCrore } from "./format";

/** A winning company's e-GP award record: totals, domains, buyers, districts and its contracts. */
export function CompanyAwardDialog({ winnerKey, name, onClose }: { winnerKey: string | null; name?: string; onClose: () => void }) {
  return (
    <Dialog open={winnerKey !== null} onClose={onClose} title={name ?? "Company"} description="Contracts won through e-GP" className="sm:max-w-2xl">
      {winnerKey !== null && <ProfileBody winnerKey={winnerKey} />}
    </Dialog>
  );
}

/** A company name that opens its award profile. */
export function CompanyLink({ name, onClick, className }: { name: string; onClick: () => void; className?: string }) {
  return (
    <button type="button" onClick={onClick} className={`text-left underline decoration-dotted underline-offset-2 hover:text-primary ${className ?? ""}`} title="Show this company's contracts">
      {name}
    </button>
  );
}

function ProfileBody({ winnerKey }: { winnerKey: string }) {
  const { data, error, loading, reload } = useAsync(() => awardService.company(winnerKey), [winnerKey]);
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading || !data) return <LoadingRows rows={4} />;

  const span = data.firstSigningDate && data.lastSigningDate ? `${formatDate(data.firstSigningDate)} – ${formatDate(data.lastSigningDate)}` : "—";
  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Fact label="Contracts won" value={String(data.contracts)} />
        <Fact label="Total value" value={formatLakhCrore(data.totalValueBdt)} />
        <Fact label="Typical value" value={data.typicalValue ? formatLakhCrore(data.typicalValue.median) : "—"} />
        <Fact label="Contracts signed" value={span} small />
      </div>

      <Group title="Domains" items={data.domains} />
      <Group title="Procuring entities" items={data.procuringEntities} />
      <div className="grid gap-5 sm:grid-cols-2">
        <Group title="Districts" items={data.districts} />
        <Group title="Methods" items={data.methods.map((m) => ({ label: m.method, contracts: m.contracts }))} />
      </div>

      {data.otherSpellings.length > 0 && (
        <p className="text-xs text-muted-foreground">Also written as: {data.otherSpellings.join(" · ")}</p>
      )}

      <div>
        <p className="mb-2 text-xs font-medium text-muted-foreground">
          Contracts {data.awards.length < data.contracts ? `(latest ${data.awards.length} of ${data.contracts})` : ""}
        </p>
        <ul className="divide-y rounded-lg border">
          {data.awards.map((a) => (
            <li key={a.id} className="flex flex-col gap-1 px-3 py-2.5 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
              <div className="min-w-0">
                <p className="line-clamp-2 text-[13px] font-medium">{a.title}</p>
                <p className="truncate text-xs text-muted-foreground">
                  {a.procuringEntity}
                  {a.district ? ` · ${a.district}` : ""} · e-GP {a.egpTenderId}
                </p>
              </div>
              <div className="shrink-0 text-xs text-muted-foreground sm:text-right">
                <p className="text-[13px] font-medium text-foreground">{formatLakhCrore(a.valueBdt)}</p>
                <p>
                  {a.procurementMethod || "—"}
                  {a.signingDate ? ` · ${formatDate(a.signingDate)}` : ""}
                </p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
        <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
        <span>{data.note}</span>
      </p>
    </div>
  );
}

function Fact({ label, value, small }: { label: string; value: string; small?: boolean }) {
  return (
    <div className="rounded-lg border bg-sage-25 px-3 py-2.5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className={small ? "mt-0.5 text-[12.5px] font-medium" : "mt-0.5 text-[15px] font-semibold tabular-nums"}>{value}</p>
    </div>
  );
}

function Group({ title, items }: { title: string; items: LabelCount[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <p className="mb-1.5 text-xs font-medium text-muted-foreground">{title}</p>
      <div className="flex flex-wrap gap-1.5">
        {items.map((i) => (
          <Badge key={i.label} variant="neutral">
            {i.label} · {i.contracts}
          </Badge>
        ))}
      </div>
    </div>
  );
}
