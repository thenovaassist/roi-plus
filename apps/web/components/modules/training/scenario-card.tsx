"use client";

import { useRouter } from "next/navigation";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StarRating } from "@/components/modules/training/star-rating";
import { Clock, User } from "lucide-react";
import { cn } from "@/lib/utils";

interface ScenarioCardProps {
  scenario: {
    id: string;
    title: string;
    description: string;
    scenario_type: string;
    difficulty: string;
    persona_name: string;
    persona_gender?: "male" | "female" | "neutral" | null;
    estimated_minutes: number;
    focus_areas: string[];
  };
  bestScore?: number | null;
}

const difficultyColors: Record<string, string> = {
  beginner: "bg-emerald-500/10 text-emerald-600 border-emerald-500/20",
  intermediate: "bg-amber-500/10 text-amber-600 border-amber-500/20",
  advanced: "bg-red-500/10 text-red-600 border-red-500/20",
};

const typeLabels: Record<string, string> = {
  listing: "Listing",
  buyer: "Buyer",
  wholesaling: "Wholesaling",
  prospecting: "Prospecting",
  difficult: "Difficult",
};

export function ScenarioCard({ scenario, bestScore }: ScenarioCardProps) {
  const router = useRouter();

  return (
    <Card
      size="sm"
      className="cursor-pointer transition-all hover:ring-primary/30 hover:ring-2"
      onClick={() => router.push(`/training/session/${scenario.id}`)}
    >
      <CardContent className="space-y-2.5">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-sm font-medium leading-tight">{scenario.title}</h3>
          <Badge
            variant="outline"
            className={cn(
              "shrink-0 text-[10px] capitalize",
              difficultyColors[scenario.difficulty]
            )}
          >
            {scenario.difficulty}
          </Badge>
        </div>

        <p className="text-xs text-muted-foreground line-clamp-2">
          {scenario.description}
        </p>

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 text-[10px] text-muted-foreground">
            <Badge variant="outline" className="text-[10px]">
              {typeLabels[scenario.scenario_type] ?? scenario.scenario_type}
            </Badge>
            <span className="flex items-center gap-1">
              <User
                className={cn(
                  "h-3 w-3",
                  scenario.persona_gender === "male"
                    ? "text-blue-500"
                    : scenario.persona_gender === "female"
                      ? "text-pink-500"
                      : undefined
                )}
              />
              {scenario.persona_name}
            </span>
            <span className="flex items-center gap-1">
              <Clock className="h-3 w-3" />
              {scenario.estimated_minutes}m
            </span>
          </div>

          {bestScore != null && bestScore > 0 && (
            <div className="flex items-center gap-1.5">
              <StarRating rating={bestScore} size="sm" />
              <span className="text-[10px] font-medium text-muted-foreground">
                {bestScore.toFixed(1)}
              </span>
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
