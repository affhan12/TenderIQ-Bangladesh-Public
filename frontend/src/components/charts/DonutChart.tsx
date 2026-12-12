import { useState } from "react";
import { formatNumber } from "@/lib/format";

export interface DonutSlice {
  label: string;
  value: number;
  color: string;
}

/** Donut chart with a legend; hovering a slice or legend row shows that slice in the centre. */
export function DonutChart({ data, centerLabel, ariaLabel }: { data: DonutSlice[]; centerLabel: string; ariaLabel: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const total = data.reduce((s, d) => s + d.value, 0);
  const r = 42;
  const c = 2 * Math.PI * r;
  const visible = data.filter((d) => d.value > 0).length;
  const gap = visible > 1 ? 1.6 : 0; // 2px surface gap between slices
  let offset = 0;
  const active = hover !== null ? data[hover] : null;
  return (
    <div className="@container">
      <div className="flex flex-col items-center gap-6 @sm:flex-row @sm:items-center">
        <svg viewBox="0 0 120 120" className="size-36 shrink-0" role="img" aria-label={ariaLabel} onPointerLeave={() => setHover(null)}>
          <circle cx="60" cy="60" r={r} fill="none" stroke="var(--color-sage-100)" strokeWidth="14" />
          {total > 0 &&
            data.map((d, i) => {
              const len = (d.value / total) * c;
              const start = offset;
              offset += len;
              if (!d.value) return null;
              return (
                <circle
                  key={d.label}
                  cx="60"
                  cy="60"
                  r={r}
                  fill="none"
                  stroke={d.color}
                  strokeWidth={hover === i ? 17 : 14}
                  strokeDasharray={`${Math.max(0.5, len - gap)} ${c - Math.max(0.5, len - gap)}`}
                  strokeDashoffset={-start}
                  transform="rotate(-90 60 60)"
                  opacity={hover === null || hover === i ? 1 : 0.45}
                  style={{ transition: "opacity 150ms, stroke-width 150ms" }}
                  onPointerEnter={() => setHover(i)}
                >
                  <title>{`${d.label}: ${formatNumber(d.value)}`}</title>
                </circle>
              );
            })}
          <text x="60" y="59" textAnchor="middle" className="fill-foreground" style={{ fontSize: 20, fontWeight: 600 }}>
            {formatNumber(active ? active.value : total)}
          </text>
          <text x="60" y="74" textAnchor="middle" className="fill-muted-foreground" style={{ fontSize: 9 }}>
            {active ? `${total ? Math.round((active.value / total) * 100) : 0}% of ${centerLabel}` : centerLabel}
          </text>
        </svg>
        <ul className="w-full space-y-1 text-[13px]" onPointerLeave={() => setHover(null)}>
          {data.map((d, i) => (
            <li
              key={d.label}
              className={`flex items-center justify-between gap-3 rounded-md px-2 py-1 transition-colors ${hover === i ? "bg-sage-50" : ""}`}
              onPointerEnter={() => setHover(i)}
            >
              <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
                <span className="size-2.5 shrink-0 rounded-sm" style={{ background: d.color }} aria-hidden />
                <span className="truncate" title={d.label}>{d.label}</span>
              </span>
              <span className="shrink-0 font-medium tabular-nums">
                {formatNumber(d.value)}
                <span className="ml-1.5 inline-block w-9 text-right text-xs font-normal text-muted-foreground">{total ? Math.round((d.value / total) * 100) : 0}%</span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
