"use client";

import { cn } from "@/lib/utils";

interface ProspectFiltersProps {
  stage: string;
  source: string;
  onStageChange: (stage: string) => void;
  onSourceChange: (source: string) => void;
}

const stages = [
  { value: "all", label: "All" },
  { value: "new", label: "New" },
  { value: "outreach", label: "Outreach" },
  { value: "responded", label: "Responded" },
  { value: "appointment", label: "Appointment" },
  { value: "converting", label: "Converting" },
];

const sources = [
  { value: "all", label: "All Sources" },
  { value: "expired", label: "Expired" },
  { value: "fsbo", label: "FSBO" },
  { value: "pre_foreclosure", label: "Pre-Foreclosure" },
  { value: "equity_search", label: "High Equity" },
  { value: "absentee", label: "Absentee" },
  { value: "csv", label: "Imported" },
];

export function ProspectFilters({ stage, source, onStageChange, onSourceChange }: ProspectFiltersProps) {
  return (
    <div className="space-y-2">
      {/* Stage chips */}
      <div className="flex flex-wrap gap-1.5">
        {stages.map((s) => (
          <button
            key={s.value}
            onClick={() => onStageChange(s.value)}
            className={cn(
              "rounded-full px-3 py-1 text-xs font-medium transition-colors",
              stage === s.value
                ? "bg-primary text-primary-foreground"
                : "bg-muted text-muted-foreground hover:bg-accent"
            )}
          >
            {s.label}
          </button>
        ))}
      </div>

      {/* Source filter */}
      <div className="flex flex-wrap gap-1.5">
        {sources.map((s) => (
          <button
            key={s.value}
            onClick={() => onSourceChange(s.value)}
            className={cn(
              "rounded-full px-2.5 py-0.5 text-[10px] font-medium transition-colors",
              source === s.value
                ? "bg-secondary text-secondary-foreground ring-1 ring-border"
                : "text-muted-foreground hover:bg-muted"
            )}
          >
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}
