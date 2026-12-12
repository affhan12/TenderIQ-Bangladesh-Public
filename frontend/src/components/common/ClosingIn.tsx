import { CalendarClock } from "lucide-react";
import { daysUntil, formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export function ClosingIn({ closingAt, className }: { closingAt: string; className?: string }) {
  const d = daysUntil(closingAt);
  const urgent = d >= 0 && d <= 3;
  const text = d < 0 ? "Closed" : d === 0 ? "Closes today" : d === 1 ? "Closes tomorrow" : `${d} days left`;
  return (
    <span className={cn("inline-flex items-center gap-1 text-xs", urgent ? "font-medium text-amber-700" : "text-muted-foreground", className)}>
      <CalendarClock className="size-3.5" aria-hidden />
      <span>{formatDate(closingAt)}</span>
      <span aria-hidden>·</span>
      <span>{text}</span>
    </span>
  );
}
