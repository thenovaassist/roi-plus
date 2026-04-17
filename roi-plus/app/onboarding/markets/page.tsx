"use client";

import { useRouter } from "next/navigation";
import { MarketWizard } from "@/components/modules/markets/market-wizard";
import type { MarketProfile } from "@/lib/markets/types";
import { toast } from "sonner";

export default function OnboardingMarketsPage() {
  const router = useRouter();

  async function handleComplete(args: {
    city: string;
    state: string;
    submarkets: string[];
    profile: MarketProfile;
  }) {
    const res = await fetch("/api/markets/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        market: {
          city: args.city,
          state: args.state,
          submarkets: args.submarkets,
          profile: args.profile,
          is_primary: true,
        },
      }),
    });

    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      toast.error(data.error ?? "Failed to save market");
      return;
    }

    toast.success("Market saved — Jarvis is ready");
    router.push("/");
  }

  function handleSkip() {
    router.push("/");
  }

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto max-w-2xl px-6 py-12 sm:py-20">
        <div className="mb-10 space-y-2">
          <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            Getting started
          </p>
          <h1 className="text-3xl font-semibold tracking-tight">
            Set up your market
          </h1>
        </div>
        <MarketWizard
          onComplete={handleComplete}
          onSkip={handleSkip}
          skipLabel="Skip for now"
          completeLabel="Looks good"
        />
      </div>
    </div>
  );
}
