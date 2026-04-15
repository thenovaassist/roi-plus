import { Handshake } from "lucide-react";

export default function DealsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Deals</h1>
        <p className="text-sm text-muted-foreground">
          Track every transaction from contract to close.
        </p>
      </div>

      <div className="flex min-h-[400px] items-center justify-center rounded-lg border border-dashed">
        <div className="text-center">
          <Handshake className="mx-auto mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            Deal Management — Phase 2
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Deal list, timeline, milestones, health scores, and contract
            parsing.
          </p>
        </div>
      </div>
    </div>
  );
}
