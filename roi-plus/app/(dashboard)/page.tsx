"use client";

import { KpiRow } from "@/components/modules/command-center/kpi-row";
import { BriefingBar } from "@/components/modules/jarvis/briefing-bar";
import { DealsAttention } from "@/components/modules/command-center/deals-attention";
import { TodaysTasks } from "@/components/modules/command-center/todays-tasks";

export default function CommandCenterPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Command Center</h1>
        <p className="text-sm text-muted-foreground">
          Your entire business at a glance.
        </p>
      </div>

      {/* Jarvis Briefing Bar */}
      <BriefingBar onOpenJarvis={() => {
        // The Jarvis sidebar toggle is controlled by the parent layout.
        // The top-bar Jarvis button already opens the sidebar.
      }} />

      {/* KPI Row */}
      <KpiRow />

      {/* Two-column: Deals + Tasks */}
      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3 space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Deals Needing Attention
          </h2>
          <DealsAttention />
        </div>

        <div className="lg:col-span-2 space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Today&apos;s Tasks
          </h2>
          <TodaysTasks />
        </div>
      </div>
    </div>
  );
}
