import type { ReactNode } from "react";

/** Small floating tooltip positioned in percent of the chart box (x, y = anchor point). */
export function ChartTooltip({ x, y, children }: { x: number; y: number; children: ReactNode }) {
  const alignRight = x > 70;
  return (
    <div
      role="status"
      className="pointer-events-none absolute z-10 min-w-28 rounded-lg border bg-card px-3 py-2 text-xs shadow-pop"
      style={{
        left: `${x}%`,
        top: `${y}%`,
        transform: `translate(${alignRight ? "calc(-100% - 10px)" : "10px"}, -50%)`,
      }}
    >
      {children}
    </div>
  );
}

/** One "■ label  value" row inside a tooltip. */
export function TooltipRow({ color, label, value }: { color?: string; label: string; value: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <span className="flex items-center gap-1.5 text-muted-foreground">
        {color && <span className="size-2 rounded-sm" style={{ background: color }} aria-hidden />}
        {label}
      </span>
      <span className="font-medium tabular-nums text-foreground">{value}</span>
    </div>
  );
}
