import { Logo } from "./Logo";

export function FullPageLoader() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background" aria-busy="true">
      <Logo />
      <div className="h-1 w-32 overflow-hidden rounded-full bg-sage-200">
        <div className="h-full w-1/3 animate-[slide-up_900ms_ease-in-out_infinite_alternate] rounded-full bg-primary" />
      </div>
      <span className="sr-only">Loading TenderIQ</span>
    </div>
  );
}
