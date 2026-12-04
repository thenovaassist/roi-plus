"use client";

import { useActivities } from "@/hooks/use-activities";
import { ActivityEntry } from "@/components/modules/deals/activity-entry";
import { AddNoteForm } from "@/components/modules/deals/add-note-form";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";

interface ActivityFeedProps {
  entityType: "deal" | "contact";
  entityId: string;
}

export function ActivityFeed({ entityType, entityId }: ActivityFeedProps) {
  const { data: activities, isLoading } = useActivities(entityType, entityId);

  return (
    <div>
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
        Activity
      </h2>

      <AddNoteForm entityType={entityType} entityId={entityId} />

      <ScrollArea className="mt-3 max-h-[400px]">
        {isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-10 w-full" />
            ))}
          </div>
        ) : !activities || activities.length === 0 ? (
          <p className="py-4 text-center text-xs text-muted-foreground">
            No activity yet.
          </p>
        ) : (
          <div className="divide-y">
            {activities.map((activity) => (
              <ActivityEntry key={activity.id} activity={activity} />
            ))}
          </div>
        )}
      </ScrollArea>
    </div>
  );
}
