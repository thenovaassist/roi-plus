import { LayoutDashboard } from "lucide-react";

export default function CommandCenterPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Command Center
        </h1>
        <p className="text-sm text-muted-foreground">
          Your entire business at a glance.
        </p>
      </div>

      <div className="flex min-h-[400px] items-center justify-center rounded-lg border border-dashed">
        <div className="text-center">
          <LayoutDashboard className="mx-auto mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            Command Center — Phase 5
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            KPIs, Jarvis briefing, deals needing attention, and today&apos;s
            tasks.
          </p>
        </div>
      </div>
    </div>
  );
}
