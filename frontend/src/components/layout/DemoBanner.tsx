import { FlaskConical } from "lucide-react";
import { isDemoMode } from "@/services";

export function DemoBanner() {
  if (!isDemoMode) return null;
  return (
    <div className="flex items-center justify-center gap-2 bg-softblue-600 px-4 py-1.5 text-center text-xs font-medium text-white">
      <FlaskConical className="size-3.5 shrink-0" aria-hidden />
      <span>
        Demo mode — not connected to the TenderIQ backend. Changes are kept only in this browser and are not saved to a server.
      </span>
    </div>
  );
}
