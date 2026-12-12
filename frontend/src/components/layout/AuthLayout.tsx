import { CircleCheckBig } from "lucide-react";
import type { ReactNode } from "react";
import { DemoBanner } from "./DemoBanner";
import { Logo } from "./Logo";

const POINTS = [
  "Search e-GP tenders across 19 procurement domains",
  "Check preliminary eligibility for any tender with reviewed requirements",
  "Every result explains each requirement: Pass, Fail, Missing or Unverified",
];

export function AuthLayout({ children, variant = "company" }: { children: ReactNode; variant?: "company" | "admin" }) {
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <DemoBanner />
      <div className="grid flex-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
        <section className="relative hidden flex-col justify-between overflow-hidden bg-forest-900 p-10 text-white lg:flex">
          <div className="pointer-events-none absolute -right-24 -top-24 size-96 rounded-full bg-emerald-400/10 blur-3xl" aria-hidden />
          <div className="pointer-events-none absolute -bottom-32 -left-16 size-96 rounded-full bg-softblue-400/10 blur-3xl" aria-hidden />
          <Logo inverted />
          <div className="relative max-w-md">
            <h2 className="text-3xl font-semibold leading-tight tracking-tight">
              {variant === "admin" ? "Keep tender data accurate and requirements reviewed." : "Find the public tenders your company can realistically win."}
            </h2>
            <ul className="mt-8 space-y-3 text-[14px] text-emerald-50/80">
              {(variant === "admin"
                ? ["Import the e-GP tender dataset", "Upload tender PDFs and review extracted requirements", "Manage company user accounts"]
                : POINTS
              ).map((p) => (
                <li key={p} className="flex gap-2.5">
                  <CircleCheckBig className="mt-0.5 size-4 shrink-0 text-emerald-300" aria-hidden />
                  {p}
                </li>
              ))}
            </ul>
          </div>
          <p className="relative text-xs text-emerald-50/50">Data source: Bangladesh e-GP portal (eprocure.gov.bd). Results are preliminary.</p>
        </section>
        <section className="flex items-center justify-center px-4 py-10 sm:px-8">
          <div className="w-full max-w-md animate-slide-up">
            <div className="mb-8 lg:hidden">
              <Logo />
            </div>
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}
