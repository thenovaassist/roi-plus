"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { useDeal } from "@/hooks/use-deal";
import { DealDetailHeader } from "@/components/modules/deals/deal-detail-header";
import { DealTimeline } from "@/components/modules/deals/deal-timeline";
import { StakeholderPanel } from "@/components/modules/deals/stakeholder-panel";
import { ActivityFeed } from "@/components/modules/deals/activity-feed";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

export default function DealDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data: deal, isLoading, error } = useDeal(id);
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-20 w-full" />
        <div className="grid grid-cols-5 gap-6">
          <div className="col-span-3 space-y-3">
            {Array.from({ length: 8 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
          <div className="col-span-2 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-16 w-full" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (error || !deal) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/deals")}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Deals
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Deal not found"}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Button variant="ghost" size="sm" onClick={() => router.push("/deals")}>
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Deals
      </Button>

      <DealDetailHeader deal={deal as unknown as Parameters<typeof DealDetailHeader>[0]["deal"]} />

      <div className="grid grid-cols-5 gap-6">
        {/* Left: Timeline */}
        <div className="col-span-3 space-y-6">
          <DealTimeline dealId={id} />
        </div>

        {/* Right: Stakeholders + Activity */}
        <div className="col-span-2 space-y-6">
          <StakeholderPanel dealId={id} />
          <ActivityFeed entityType="deal" entityId={id} />
        </div>
      </div>
    </div>
  );
}
