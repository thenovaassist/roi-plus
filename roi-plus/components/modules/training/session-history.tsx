"use client";

import { useRouter } from "next/navigation";
import { useTrainingSessions } from "@/hooks/use-training";
import { StarRating } from "@/components/modules/training/star-rating";
import { Skeleton } from "@/components/ui/skeleton";
import { Clock, GraduationCap } from "lucide-react";

export function SessionHistory() {
  const { data: sessions, isLoading } = useTrainingSessions();
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-14 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  if (!sessions || sessions.length === 0) {
    return (
      <div className="flex min-h-[150px] flex-col items-center justify-center rounded-lg border border-dashed">
        <GraduationCap className="mb-2 h-8 w-8 text-muted-foreground/30" />
        <p className="text-sm text-muted-foreground">No sessions yet</p>
        <p className="text-xs text-muted-foreground/60">
          Complete a practice session to see your history.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      {sessions.map((session: any) => {
        const date = new Date(session.created_at);
        const formatted = date.toLocaleDateString("en-US", {
          month: "short",
          day: "numeric",
        });

        return (
          <button
            key={session.id}
            onClick={() => router.push(`/training/results/${session.id}`)}
            className="flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-muted/30"
          >
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate">
                {session.scenario_title}
              </p>
              <div className="flex items-center gap-2 text-[10px] text-muted-foreground">
                <span className="capitalize">{session.scenario_type}</span>
                {session.duration_seconds != null &&
                  session.duration_seconds > 0 && (
                    <span className="flex items-center gap-0.5">
                      <Clock className="h-2.5 w-2.5" />
                      {Math.floor(session.duration_seconds / 60)}m
                    </span>
                  )}
                <span>{formatted}</span>
              </div>
            </div>
            {session.overall_stars > 0 && (
              <div className="flex items-center gap-1.5 shrink-0">
                <StarRating rating={session.overall_stars} size="sm" />
                <span className="text-xs font-medium tabular-nums">
                  {Number(session.overall_stars).toFixed(1)}
                </span>
              </div>
            )}
          </button>
        );
      })}
    </div>
  );
}
