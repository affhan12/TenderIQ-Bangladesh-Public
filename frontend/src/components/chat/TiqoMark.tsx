/**
 * "TiQO", the TenderIQ assistant mascot: a speech-bubble robot in the brand colours
 * (forest #10301f, emerald #34d399, soft blue #93b4f0 — the same palette as LogoMark).
 */
import { cn } from "@/lib/utils";

export function TiqoMark({ className, inverted }: { className?: string; inverted?: boolean }) {
  const body = inverted ? "#ecfdf5" : "#10301f";
  const face = inverted ? "#059669" : "#34d399";
  return (
    <svg viewBox="0 0 32 32" className={cn("size-8", className)} aria-hidden>
      <path d="M16 7.5V4.5" stroke={face} strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="16" cy="3.4" r="2.1" fill="#93b4f0" />
      <rect x="4" y="7" width="24" height="18" rx="7" fill={body} />
      <path d="M9.5 23.5 7.6 29.6 15.5 24.6Z" fill={body} />
      <rect x="10" y="12.5" width="3.2" height="5.2" rx="1.6" fill={face} />
      <rect x="18.8" y="12.5" width="3.2" height="5.2" rx="1.6" fill={face} />
      <path d="M13.2 20.4q2.8 2.4 5.6 0" stroke={face} strokeWidth="1.7" strokeLinecap="round" fill="none" />
      <circle cx="8.6" cy="19.6" r="1.3" fill="#93b4f0" opacity="0.6" />
      <circle cx="23.4" cy="19.6" r="1.3" fill="#93b4f0" opacity="0.6" />
    </svg>
  );
}
