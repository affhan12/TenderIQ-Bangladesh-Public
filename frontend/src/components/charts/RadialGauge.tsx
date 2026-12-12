import { SERIES } from "@/lib/chartColors";

/** Ring gauge showing one share (0–100 %) with the figure in the centre. */
export function RadialGauge({
  value,
  max = 100,
  label,
  caption,
  color = SERIES[0],
  size = 144,
}: {
  value: number;
  max?: number;
  label: string;
  caption?: string;
  color?: string;
  size?: number;
}) {
  const pct = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  const r = 50;
  const c = 2 * Math.PI * r;
  const arc = c * 0.75; // 270° gauge
  const len = (pct / 100) * arc;
  return (
    <figure className="flex flex-col items-center" aria-label={`${label}: ${Math.round(pct)}%`}>
      <svg viewBox="0 0 120 120" style={{ width: size, height: size }} role="img" aria-hidden>
        <g transform="rotate(135 60 60)">
          <circle cx="60" cy="60" r={r} fill="none" stroke="var(--color-sage-100)" strokeWidth="10" strokeLinecap="round" strokeDasharray={`${arc} ${c}`} />
          {len > 0 && (
            <circle
              cx="60"
              cy="60"
              r={r}
              fill="none"
              stroke={color}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={`${len} ${c}`}
              style={{ transition: "stroke-dasharray 700ms cubic-bezier(.2,.8,.2,1)" }}
            />
          )}
        </g>
        <text x="60" y="62" textAnchor="middle" className="fill-foreground" style={{ fontSize: 24, fontWeight: 600 }}>
          {Math.round(pct)}%
        </text>
        {caption && (
          <text x="60" y="78" textAnchor="middle" className="fill-muted-foreground" style={{ fontSize: 9 }}>
            {caption}
          </text>
        )}
      </svg>
      <figcaption className="-mt-3 text-center text-[13px] text-muted-foreground">{label}</figcaption>
    </figure>
  );
}
