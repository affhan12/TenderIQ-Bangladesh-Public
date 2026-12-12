import { formatNumber } from "@/lib/format";

export interface HBarDatum {
  label: string;
  value: number;
  highlight?: boolean;
}

/** Horizontal bar chart: one bar per category, value printed at the bar end. */
export function HBarChart({ data, ariaLabel, valueSuffix }: { data: HBarDatum[]; ariaLabel: string; valueSuffix?: string }) {
  const max = Math.max(1, ...data.map((d) => d.value));
  return (
    <div role="img" aria-label={ariaLabel} className="space-y-2.5">
      {data.map((d) => (
        <div key={d.label} className="grid grid-cols-[minmax(0,11rem)_1fr] items-center gap-3 text-[13px] sm:grid-cols-[minmax(0,14rem)_1fr]">
          <span className="truncate text-muted-foreground" title={d.label}>
            {d.label}
          </span>
          <div className="flex items-center gap-2">
            <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-sage-100">
              <div
                className={d.highlight ? "h-full rounded-full bg-primary" : "h-full rounded-full bg-softblue-400"}
                style={{ width: `${(d.value / max) * 100}%`, transition: "width 600ms cubic-bezier(.2,.8,.2,1)" }}
              />
            </div>
            <span className="w-12 text-right font-medium tabular-nums">
              {formatNumber(d.value)}
              {valueSuffix}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}
