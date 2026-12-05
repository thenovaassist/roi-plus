"use client";

import { ScenarioGrid } from "@/components/modules/training/scenario-grid";
import { SessionHistory } from "@/components/modules/training/session-history";
import { StarRating } from "@/components/modules/training/star-rating";
import { useTrainingStats } from "@/hooks/use-training";
import { GraduationCap } from "lucide-react";

export default function TrainingPage() {
  const { data: stats } = useTrainingStats();

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Role-Play Lab
          </h1>
          <p className="text-sm text-muted-foreground">
            Practice real conversations with AI partners. Get scored and improve.
          </p>
        </div>

        {stats && stats.totalSessions > 0 && (
          <div className="flex items-center gap-4 rounded-lg border px-4 py-2.5">
            <div className="text-right">
              <p className="text-xs text-muted-foreground">Sessions</p>
              <p className="text-lg font-semibold tabular-nums">
                {stats.totalSessions}
              </p>
            </div>
            <div className="h-8 w-px bg-border" />
            <div className="text-right">
              <p className="text-xs text-muted-foreground">Avg Score</p>
              <div className="flex items-center gap-1.5">
                <StarRating rating={stats.avgStars} size="sm" />
                <span className="text-sm font-semibold tabular-nums">
                  {stats.avgStars.toFixed(1)}
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Scenario grid */}
      <ScenarioGrid />

      {/* Session history */}
      <div>
        <h2 className="mb-3 text-lg font-medium">Recent Sessions</h2>
        <SessionHistory />
      </div>
    </div>
  );
}
