"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { useScenario } from "@/hooks/use-scenarios";
import { RoleplaySession } from "@/components/modules/training/roleplay-session";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ArrowLeft } from "lucide-react";
import { cn } from "@/lib/utils";

const difficultyColors: Record<string, string> = {
  beginner: "bg-emerald-500/10 text-emerald-600 border-emerald-500/20",
  intermediate: "bg-amber-500/10 text-amber-600 border-amber-500/20",
  advanced: "bg-red-500/10 text-red-600 border-red-500/20",
};

export default function SessionPage({
  params,
}: {
  params: Promise<{ scenarioId: string }>;
}) {
  const { scenarioId } = use(params);
  const { data: scenario, isLoading, error } = useScenario(scenarioId);
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-40 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (error || !scenario) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/training")}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Training
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Scenario not found"}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => router.push("/training")}
      >
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Training
      </Button>

      {/* Scenario header */}
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">
            {scenario.title}
          </h1>
          <div className="mt-1 flex items-center gap-2">
            <Badge
              variant="outline"
              className={cn(
                "text-[10px] capitalize",
                difficultyColors[scenario.difficulty]
              )}
            >
              {scenario.difficulty}
            </Badge>
            <Badge variant="outline" className="text-[10px] capitalize">
              {scenario.scenario_type}
            </Badge>
            <span className="text-xs text-muted-foreground">
              ~{scenario.estimated_minutes} min
            </span>
          </div>
        </div>
      </div>

      {/* Roleplay session */}
      <RoleplaySession scenario={scenario as any} />
    </div>
  );
}
