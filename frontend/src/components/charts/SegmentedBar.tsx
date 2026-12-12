import { formatNumber } from "@/lib/format";

export interface Segment {
  label: string;
  value: number;
  color: string;
}

/** One 100 % bar split into segments, with a legend table of counts and shares underneath. */
export function SegmentedBar({ data, ariaLabel }: { data: Segment[]; ariaLabel: string }) {
  const total = data.reduce((s, d) => s + d.value, 0);
  return (
    <div className="space-y-4">
      <div role="img" aria-label={ariaLabel} className="flex h-4 w-full gap-[2px] overflow-hidden rounded-full bg-sage-100">
        {total > 0 &&
          data
            .filter((d) => d.value > 0)
            .map((d) => (
              <div key={d.label} className="h-full" title={`${d.label}: ${formatNumber(d.value)}`} style={{ flexGrow: d.value, flexBasis: 0, background: d.color, transition: "flex-grow 600ms cubic-bezier(.2,.8,.2,1)" }} />
            ))}
      </div>
      <ul className="grid gap-x-6 gap-y-2 text-[13px] sm:grid-cols-2">
        {data.map((d) => (
          <li key={d.label} className="flex items-center justify-between gap-3">
            <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
              <span className="size-2.5 shrink-0 rounded-sm" style={{ background: d.color }} aria-hidden />
              <span className="truncate">{d.label}</span>
            </span>
            <span className="shrink-0 font-medium tabular-nums">
              {formatNumber(d.value)}
              <span className="ml-1.5 inline-block w-9 text-right text-xs font-normal text-muted-foreground">{total ? Math.round((d.value / total) * 100) : 0}%</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
