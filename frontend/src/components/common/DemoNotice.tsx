import { FlaskConical } from "lucide-react";
import type { ReactNode } from "react";
import { isDemoMode } from "@/services";
import { cn } from "@/lib/utils";

/** Inline label shown next to data produced by the demo layer. Renders nothing when connected to the backend. */
export function DemoNotice({ children, className }: { children: ReactNode; className?: string }) {
  if (!isDemoMode) return null;
  return (
    <div className={cn("flex items-start gap-2 rounded-lg border border-dashed border-softblue-300 bg-softblue-50/70 px-3 py-2 text-[12.5px] text-softblue-700", className)}>
      <FlaskConical className="mt-0.5 size-3.5 shrink-0" aria-hidden />
      <span>{children}</span>
    </div>
  );
}

export function DemoTag() {
  if (!isDemoMode) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-softblue-200 bg-softblue-50 px-1.5 py-px text-[10.5px] font-semibold uppercase tracking-wide text-softblue-700">
      Demo data
    </span>
  );
}
