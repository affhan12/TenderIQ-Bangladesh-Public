import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} aria-hidden>
      <rect width="32" height="32" rx="8" fill="#10301f" />
      <path d="M9 11h14M16 11v12" stroke="#34d399" strokeWidth="3" strokeLinecap="round" />
      <circle cx="22.5" cy="21.5" r="2.5" fill="#93b4f0" />
    </svg>
  );
}

export function Logo({ inverted, className }: { inverted?: boolean; className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <LogoMark className={inverted ? "ring-1 ring-white/10 rounded-lg" : undefined} />
      <div className="leading-tight">
        <p className={cn("text-[15px] font-semibold tracking-tight", inverted ? "text-white" : "text-forest-900")}>TenderIQ</p>
        <p className={cn("text-[10.5px] font-medium uppercase tracking-[0.14em]", inverted ? "text-emerald-300/80" : "text-sage-500")}>Bangladesh</p>
      </div>
    </div>
  );
}
