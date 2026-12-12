import { Check, Copy, ExternalLink } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Opens the tender's own notice page on e-GP. e-GP opens notices with a POST form to
 * ViewTender.jsp (fields id and h=t); a plain link cannot do that, so this submits the same form.
 */
const EGP_VIEW_TENDER = "https://www.eprocure.gov.bd/resources/common/ViewTender.jsp";

export function EgpTenderLink({ egpTenderId, className }: { egpTenderId: string; className?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(egpTenderId);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };
  return (
    <div className={cn("flex flex-wrap items-center gap-x-4 gap-y-2 text-[13px]", className)}>
      <form method="POST" action={EGP_VIEW_TENDER} target="_blank" className="inline">
        <input type="hidden" name="id" value={egpTenderId} />
        <input type="hidden" name="h" value="t" />
        <button type="submit" className="inline-flex items-center gap-1.5 font-medium text-primary hover:underline">
          Open this tender on e-GP <ExternalLink className="size-3.5" aria-hidden />
        </button>
      </form>
      <button type="button" onClick={copy} className="inline-flex items-center gap-1.5 text-muted-foreground hover:text-foreground" aria-label={`Copy e-GP tender ID ${egpTenderId}`}>
        {copied ? <Check className="size-3.5 text-primary" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
        {copied ? "Copied" : `Copy ID ${egpTenderId}`}
      </button>
    </div>
  );
}
