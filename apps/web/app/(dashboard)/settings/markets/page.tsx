"use client";

import { MarketList } from "@/components/modules/markets/market-list";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

export default function SettingsMarketsPage() {
  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <Link
          href="/settings"
          className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft className="h-3 w-3" />
          Settings
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">Markets</h1>
        <p className="text-sm text-muted-foreground">
          Manage the markets and submarkets you work in. Jarvis uses the primary market to generate personalized insights.
        </p>
      </div>
      <MarketList />
    </div>
  );
}
