import type { LucideIcon } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: number | string;
  hint?: string;
  icon: LucideIcon;
  tone?: "green" | "blue" | "sage" | "amber";
  to?: string;
}

const tones = {
  green: "bg-emerald-50 text-emerald-700",
  blue: "bg-softblue-50 text-softblue-600",
  sage: "bg-sage-100 text-sage-700",
  amber: "bg-amber-50 text-amber-700",
};

export function StatCard({ label, value, hint, icon: Icon, tone = "green", to }: StatCardProps) {
  const body = (
    <>
      <div className="flex min-h-9 items-start justify-between gap-3">
        <p className="text-[13px] font-medium leading-snug text-muted-foreground">{label}</p>
        <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-lg", tones[tone])}>
          <Icon className="size-4" aria-hidden />
        </span>
      </div>
      <p className="mt-1.5 text-[22px] font-semibold tracking-tight tabular-nums sm:text-[26px]">{value}</p>
      {hint && <p className="mt-0.5 text-xs leading-snug text-muted-foreground">{hint}</p>}
    </>
  );
  const cls = "block h-full min-w-0 rounded-xl border bg-card p-3.5 shadow-card transition-shadow sm:p-4";
  return to ? (
    <Link to={to} className={cn(cls, "hover:border-sage-300 hover:shadow-pop")}>
      {body}
    </Link>
  ) : (
    <div className={cls}>{body}</div>
  );
}
