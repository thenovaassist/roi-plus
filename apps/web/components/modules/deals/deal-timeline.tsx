"use client";

import { useMilestones } from "@/hooks/use-deal";
import { MilestoneItem } from "@/components/modules/deals/milestone-item";
import { MilestoneForm } from "@/components/modules/deals/milestone-form";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Calendar } from "lucide-react";
import { toast } from "sonner";

interface DealTimelineProps {
  dealId: string;
}

export function DealTimeline({ dealId }: DealTimelineProps) {
  const { data: milestones, isLoading } = useMilestones(dealId);

  function handleSyncAll() {
    const withDates = milestones?.filter((m: any) => m.milestone_date) ?? [];
    if (withDates.length === 0) {
      toast.error("No milestones have dates set. Set dates first.");
      return;
    }
    // Open .ics download for each milestone with a date
    // TODO: Replace with a single bulk .ics endpoint for better UX
    withDates.forEach((m: any, i: number) => {
      setTimeout(() => {
        window.open(`/api/deals/${dealId}/milestones/${m.id}/calendar`, "_blank");
      }, i * 300); // Small delay to prevent popup blocking
    });
    toast.success(`Downloading ${withDates.length} calendar events`);
  }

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
        <div className="flex items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            className="gap-1"
            onClick={handleSyncAll}
          >
            <Calendar className="h-3.5 w-3.5" />
            Sync All
          </Button>
          <MilestoneForm dealId={dealId} />
        </div>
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
