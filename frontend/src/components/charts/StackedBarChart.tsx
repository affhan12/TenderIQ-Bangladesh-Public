import { useState } from "react";
import { formatNumber } from "@/lib/format";
import { ChartTooltip, TooltipRow } from "./ChartTooltip";

export interface StackSeries {
  key: string;
  label: string;
  color: string;
}

export interface StackRow {
  label: string;
  values: Record<string, number>;
}

/** Horizontal stacked bars: one row per category, segments per series, total at the bar end. */
export function StackedBarChart({ rows, series, ariaLabel }: { rows: StackRow[]; series: StackSeries[]; ariaLabel: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const total = (r: StackRow) => series.reduce((s, x) => s + (r.values[x.key] ?? 0), 0);
  const max = Math.max(1, ...rows.map(total));
  return (
    <div className="space-y-4">
      <Legend series={series} />
      <div role="img" aria-label={ariaLabel} className="relative space-y-2" onPointerLeave={() => setHover(null)}>
        {rows.map((r, i) => {
          const t = total(r);
          return (
            <div
              key={r.label}
              className={`grid grid-cols-[minmax(0,10rem)_1fr_3rem] items-center gap-3 rounded-md px-1 py-0.5 text-[13px] transition-colors sm:grid-cols-[minmax(0,13rem)_1fr_3.5rem] ${hover === i ? "bg-sage-50" : ""}`}
              onPointerEnter={() => setHover(i)}
            >
              <span className="truncate text-muted-foreground" title={r.label}>
                {r.label}
              </span>
              <div className="flex h-3 gap-[2px]" style={{ width: `${(t / max) * 100}%`, minWidth: t ? 4 : 0 }}>
                {series.map((s, j) => {
                  const v = r.values[s.key] ?? 0;
                  if (!v) return null;
                  const last = series.slice(j + 1).every((x) => !(r.values[x.key] ?? 0));
                  return (
                    <div
                      key={s.key}
                      className="h-full first:rounded-l-sm"
                      style={{ flexGrow: v, flexBasis: 0, background: s.color, borderTopRightRadius: last ? 4 : 0, borderBottomRightRadius: last ? 4 : 0, transition: "flex-grow 600ms cubic-bezier(.2,.8,.2,1)" }}
                    />
                  );
                })}
              </div>
              <span className="text-right font-medium tabular-nums">{formatNumber(t)}</span>
            </div>
          );
        })}
        {hover !== null && (
          <ChartTooltip x={60} y={((hover + 0.5) / rows.length) * 100}>
            <p className="mb-1 font-medium">{rows[hover].label}</p>
            {series.map((s) => (
              <TooltipRow key={s.key} color={s.color} label={s.label} value={formatNumber(rows[hover].values[s.key] ?? 0)} />
            ))}
          </ChartTooltip>
        )}
      </div>
    </div>
  );
}

export function Legend({ series }: { series: { label: string; color: string }[] }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {series.map((s) => (
        <li key={s.label} className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm" style={{ background: s.color }} aria-hidden />
          {s.label}
        </li>
      ))}
    </ul>
  );
}
