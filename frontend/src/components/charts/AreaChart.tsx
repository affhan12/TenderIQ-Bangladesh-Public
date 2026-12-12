import { useId, useState } from "react";
import { AXIS, GRID, SERIES } from "@/lib/chartColors";
import { formatNumber } from "@/lib/format";
import { ChartTooltip, TooltipRow } from "./ChartTooltip";

export interface AreaDatum {
  label: string;
  value: number;
}

/** Smooth area chart for a count over consecutive periods, with a hover crosshair and tooltip. */
export function AreaChart({
  data,
  ariaLabel,
  color = SERIES[0],
  height = 220,
  valueLabel = "Tenders",
}: {
  data: AreaDatum[];
  ariaLabel: string;
  color?: string;
  height?: number;
  valueLabel?: string;
}) {
  const gid = useId().replace(/:/g, "");
  const [hover, setHover] = useState<number | null>(null);
  const W = 640;
  const H = height;
  const pad = { l: 36, r: 12, t: 14, b: 30 };
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  const max = Math.max(1, ...data.map((d) => d.value));
  const step = Math.pow(10, Math.floor(Math.log10(max)));
  const niceMax = Math.ceil(max / step) * step;
  const ticks = [0, niceMax / 2, niceMax];
  const n = Math.max(1, data.length - 1);
  const x = (i: number) => pad.l + (innerW * i) / n;
  const y = (v: number) => pad.t + innerH - (v / niceMax) * innerH;
  const pts = data.map((d, i) => [x(i), y(d.value)] as const);

  // Monotone-ish smoothing: cubic segments with horizontal control points (never overshoots below zero).
  const line = pts.map(([px, py], i) => {
    if (i === 0) return `M${px},${py}`;
    const [qx, qy] = pts[i - 1];
    const mx = (qx + px) / 2;
    return `C${mx},${qy} ${mx},${py} ${px},${py}`;
  }).join(" ");
  const area = pts.length ? `${line} L${x(data.length - 1)},${y(0)} L${x(0)},${y(0)} Z` : "";
  const every = Math.max(1, Math.ceil(data.length / 7));
  const peak = data.reduce((best, d, i) => (d.value > data[best].value ? i : best), 0);

  const onMove = (e: React.PointerEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * innerW;
    setHover(Math.min(data.length - 1, Math.max(0, Math.round((px / innerW) * n))));
  };

  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label={ariaLabel}>
        <defs>
          <linearGradient id={`area-${gid}`} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.28" />
            <stop offset="100%" stopColor={color} stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {ticks.map((t) => (
          <g key={t}>
            <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke={t === 0 ? AXIS : GRID} />
            <text x={pad.l - 8} y={y(t) + 3.5} textAnchor="end" style={{ fontSize: 10 }} className="fill-muted-foreground tabular-nums">
              {formatNumber(t)}
            </text>
          </g>
        ))}
        <path d={area} fill={`url(#area-${gid})`} />
        <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {data.map((d, i) =>
          i % every === 0 || i === data.length - 1 ? (
            <text key={d.label} x={x(i)} y={H - 10} textAnchor={i === 0 ? "start" : i === data.length - 1 ? "end" : "middle"} style={{ fontSize: 10 }} className="fill-muted-foreground">
              {d.label}
            </text>
          ) : null,
        )}
        {hover === null && data.length > 0 && data[peak].value > 0 && (
          <g>
            <circle cx={x(peak)} cy={y(data[peak].value)} r="4" fill={color} stroke="#fff" strokeWidth="2" />
            <text x={x(peak)} y={y(data[peak].value) - 9} textAnchor="middle" style={{ fontSize: 10, fontWeight: 600 }} className="fill-foreground">
              {formatNumber(data[peak].value)}
            </text>
          </g>
        )}
        {hover !== null && (
          <g pointerEvents="none">
            <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={y(0)} stroke={AXIS} strokeDasharray="3 3" />
            <circle cx={x(hover)} cy={y(data[hover].value)} r="4.5" fill={color} stroke="#fff" strokeWidth="2" />
          </g>
        )}
        <rect x={pad.l} y={pad.t} width={innerW} height={innerH} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
      </svg>
      {hover !== null && (
        <ChartTooltip x={(x(hover) / W) * 100} y={(y(data[hover].value) / H) * 100}>
          <p className="mb-1 font-medium">{data[hover].label}</p>
          <TooltipRow color={color} label={valueLabel} value={formatNumber(data[hover].value)} />
        </ChartTooltip>
      )}
    </div>
  );
}
