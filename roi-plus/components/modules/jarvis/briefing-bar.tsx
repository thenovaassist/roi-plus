"use client";

import { useInsights } from "@/hooks/use-insights";
import { AlertCircle, AlertTriangle, Sparkles, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface BriefingBarProps {
  onOpenJarvis: () => void;
}

export function BriefingBar({ onOpenJarvis }: BriefingBarProps) {
  const { data: insights } = useInsights();

  // Show the most urgent insight
  const topInsight = insights?.[0];
  if (!topInsight) return null;

  const config = {
    critical: { icon: AlertCircle, bg: "bg-destructive/5 border-destructive/20", text: "text-destructive" },
    warning: { icon: AlertTriangle, bg: "bg-warning/5 border-warning/20", text: "text-warning" },
    info: { icon: Sparkles, bg: "bg-primary/5 border-primary/20", text: "text-primary" },
  }[topInsight.urgency];

  const Icon = config.icon;
  const totalCount = insights?.length ?? 0;

  return (
    <button
      onClick={onOpenJarvis}
      className={cn(
        "flex w-full items-center gap-3 rounded-lg border px-4 py-3 text-left transition-colors hover:bg-muted/50",
        config.bg
      )}
    >
      <Icon className={cn("h-4 w-4 shrink-0", config.text)} />
      <div className="flex-1 min-w-0">
        <p className="text-sm font-medium truncate">{topInsight.summary}</p>
      </div>
      {totalCount > 1 && (
        <span className="shrink-0 text-xs text-muted-foreground">
          +{totalCount - 1} more
        </span>
      )}
      <ChevronRight className="h-4 w-4 shrink-0 text-muted-foreground" />
    </button>
  );
}
