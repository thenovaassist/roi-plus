"use client";

import { useMilestones } from "@/hooks/use-deal";
import { MilestoneItem } from "@/components/modules/deals/milestone-item";
import { MilestoneForm } from "@/components/modules/deals/milestone-form";
import { Skeleton } from "@/components/ui/skeleton";

interface DealTimelineProps {
  dealId: string;
}

export function DealTimeline({ dealId }: DealTimelineProps) {
  const { data: milestones, isLoading } = useMilestones(dealId);

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-12 w-full" />
        ))}
      </div>
    );
  }

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Timeline
        </h2>
        <MilestoneForm dealId={dealId} />
      </div>
      <div className="divide-y">
        {milestones?.map((milestone) => (
          <MilestoneItem
            key={milestone.id}
            milestone={milestone}
            dealId={dealId}
          />
        ))}
        {(!milestones || milestones.length === 0) && (
          <p className="py-6 text-center text-sm text-muted-foreground">
            No milestones yet. Add one to start tracking.
          </p>
        )}
      </div>
    </div>
  );
}
