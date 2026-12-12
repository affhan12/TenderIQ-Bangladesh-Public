import { useState } from "react";
import { AXIS, GRID } from "@/lib/chartColors";
import { formatNumber } from "@/lib/format";
import { ChartTooltip, TooltipRow } from "./ChartTooltip";

export interface ColumnDatum {
  label: string;
  value: number;
}

/** Path for a column with rounded top corners only (anchored flat on the baseline). */
function columnPath(x: number, y: number, w: number, h: number, r = 4) {
  if (h <= 0) return "";
  const rr = Math.min(r, w / 2, h);
  return `M${x},${y + h} V${y + rr} Q${x},${y} ${x + rr},${y} H${x + w - rr} Q${x + w},${y} ${x + w},${y + rr} V${y + h} Z`;
}

/** Vertical column chart with gridlines and a hover tooltip; used for counts over consecutive periods. */
export function ColumnChart({ data, ariaLabel, color = "var(--color-softblue-400)", valueLabel = "Tenders" }: { data: ColumnDatum[]; ariaLabel: string; color?: string; valueLabel?: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 640;
  const H = 220;
  const pad = { l: 36, r: 8, t: 16, b: 30 };
  const max = Math.max(1, ...data.map((d) => d.value));
  const step = Math.pow(10, Math.floor(Math.log10(max)));
  const niceMax = Math.ceil(max / step) * step;
  const ticks = [0, niceMax / 2, niceMax];
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const slot = innerW / Math.max(1, data.length);
  const bw = Math.min(40, slot * 0.62);
  const y = (v: number) => pad.t + innerH - (v / niceMax) * innerH;
  // Dense charts (e.g. 30 days): label every n-th column (and the last) and print values on hover only.
  const dense = data.length > 12;
  const every = dense ? Math.ceil(data.length / 8) : 1;
  const showLabel = (i: number) => !dense || i % every === 0 || i === data.length - 1;
  const cx = (i: number) => pad.l + slot * (i + 0.5);
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={ariaLabel} onPointerLeave={() => setHover(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke={t === 0 ? AXIS : GRID} />
            <text x={pad.l - 8} y={y(t) + 3.5} textAnchor="end" style={{ fontSize: 10 }} className="fill-muted-foreground tabular-nums">
              {formatNumber(t)}
            </text>
          </g>
        ))}
        {data.map((d, i) => (
          <g key={d.label} onPointerEnter={() => setHover(i)}>
            <rect x={pad.l + slot * i} y={pad.t} width={slot} height={innerH} fill={hover === i ? "var(--color-sage-50)" : "transparent"} />
            <path d={columnPath(cx(i) - bw / 2, y(d.value), bw, y(0) - y(d.value))} fill={color} opacity={hover === null || hover === i ? 1 : 0.55} />
            {!dense && (
              <text x={cx(i)} y={y(d.value) - 5} textAnchor="middle" style={{ fontSize: 10, fontWeight: 600 }} className="fill-foreground tabular-nums">
                {formatNumber(d.value)}
              </text>
            )}
            {showLabel(i) && (
              <text x={cx(i)} y={H - 10} textAnchor="middle" style={{ fontSize: 10 }} className="fill-muted-foreground">
                {d.label}
              </text>
            )}
          </g>
        ))}
      </svg>
      {hover !== null && (
        <ChartTooltip x={(cx(hover) / W) * 100} y={(y(data[hover].value) / H) * 100}>
          <p className="mb-1 font-medium">{data[hover].label}</p>
          <TooltipRow color={color} label={valueLabel} value={formatNumber(data[hover].value)} />
        </ChartTooltip>
      )}
    </div>
  );
}
