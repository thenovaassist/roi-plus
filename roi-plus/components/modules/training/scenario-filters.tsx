"use client";

import { cn } from "@/lib/utils";

interface ScenarioFiltersProps {
  type: string;
  difficulty: string;
  onTypeChange: (type: string) => void;
  onDifficultyChange: (difficulty: string) => void;
}

const types = [
  { value: "all", label: "All" },
  { value: "listing", label: "Listing" },
  { value: "buyer", label: "Buyer" },
  { value: "wholesaling", label: "Wholesaling" },
  { value: "prospecting", label: "Prospecting" },
  { value: "difficult", label: "Difficult" },
];

const difficulties = [
  { value: "all", label: "All" },
  { value: "beginner", label: "Beginner" },
  { value: "intermediate", label: "Intermediate" },
  { value: "advanced", label: "Advanced" },
];

export function ScenarioFilters({
  type,
  difficulty,
  onTypeChange,
  onDifficultyChange,
}: ScenarioFiltersProps) {
  return (
    <div className="space-y-2">
      {/* Type chips */}
      <div className="flex flex-wrap gap-1.5">
        {types.map((t) => (
          <button
            key={t.value}
            onClick={() => onTypeChange(t.value)}
            className={cn(
              "rounded-full px-3 py-1 text-xs font-medium transition-colors",
              type === t.value
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-muted-foreground hover:bg-accent"
            )}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Difficulty chips */}
      <div className="flex flex-wrap gap-1.5">
        {difficulties.map((d) => (
          <button
            key={d.value}
            onClick={() => onDifficultyChange(d.value)}
            className={cn(
              "rounded-full px-2.5 py-0.5 text-[10px] font-medium transition-colors",
              difficulty === d.value
                ? "bg-secondary text-secondary-foreground ring-1 ring-border"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            {d.label}
          </button>
        ))}
      </div>
    </div>
  );
}
