"use client";

import Link from "next/link";
import { KpiRow } from "@/components/modules/command-center/kpi-row";
import { BriefingBar } from "@/components/modules/jarvis/briefing-bar";
import { DealsAttention } from "@/components/modules/command-center/deals-attention";
import { TodaysTasks } from "@/components/modules/command-center/todays-tasks";
import { Button } from "@/components/ui/button";
import { useUser } from "@/hooks/use-user";
import { MapPin, ArrowRight, X } from "lucide-react";
import { useState } from "react";

export default function CommandCenterPage() {
  const { data: profile } = useUser();
  const [bannerDismissed, setBannerDismissed] = useState(false);

  const prefs = (profile?.preferences as Record<string, any>) ?? {};
  const markets = prefs.markets?.markets ?? [];
  const showMarketBanner = !bannerDismissed && markets.length === 0 && profile;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Command Center</h1>
        <p className="text-sm text-muted-foreground">
          Your entire business at a glance.
        </p>
      </div>

      {showMarketBanner && (
        <div className="flex items-center justify-between gap-4 rounded-xl border bg-muted/40 p-4">
          <div className="flex items-start gap-3">
            <div className="rounded-lg bg-background p-2 ring-1 ring-foreground/10">
              <MapPin className="h-4 w-4" />
            </div>
            <div className="space-y-0.5">
              <p className="text-sm font-medium">Complete your market setup</p>
              <p className="text-xs text-muted-foreground">
                Tell Jarvis where you work so it can give you personalized insights and talking points.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <Link href="/onboarding/markets">
              <Button size="sm">
                Set up
                <ArrowRight className="ml-1 h-3.5 w-3.5" />
              </Button>
            </Link>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={() => setBannerDismissed(true)}
              aria-label="Dismiss"
            >
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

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
