"use client";

import { useRouter } from "next/navigation";
import { AlertTriangle, Info, AlertCircle, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDismissInsight } from "@/hooks/use-insights";
import { cn } from "@/lib/utils";
import type { Database } from "@/types/database";

type Insight = Database["public"]["Tables"]["jarvis_insights"]["Row"];

const urgencyConfig = {
  critical: { icon: AlertCircle, color: "border-destructive/30 bg-destructive/5", iconColor: "text-destructive", label: "Critical" },
  warning: { icon: AlertTriangle, color: "border-warning/30 bg-warning/5", iconColor: "text-warning", label: "Warning" },
  info: { icon: Info, color: "border-border bg-muted/30", iconColor: "text-muted-foreground", label: "Info" },
};

interface InsightCardProps {
  insight: Insight;
}

export function InsightCard({ insight }: InsightCardProps) {
  const router = useRouter();
  const dismissMutation = useDismissInsight();
  const config = urgencyConfig[insight.urgency];
  const Icon = config.icon;

  const action = insight.suggested_action as { type: string; label: string; payload: Record<string, string> } | null;

  function handleAction() {
    if (!action) return;
    if (action.type === "navigate" && action.payload?.url) {
      router.push(action.payload.url);
    }
  }

  return (
    <div className={cn("rounded-lg border p-3 space-y-2", config.color)}>
      <div className="flex items-start gap-2">
        <Icon className={cn("h-4 w-4 mt-0.5 shrink-0", config.iconColor)} />
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium leading-snug">{insight.summary}</p>
          {insight.detail && (
            <p className="mt-1 text-xs text-muted-foreground leading-relaxed">{insight.detail}</p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="h-5 w-5 shrink-0"
          onClick={() => dismissMutation.mutate(insight.id)}
        >
          <X className="h-3 w-3" />
        </Button>
      </div>
      {action && (
        <Button size="sm" variant="outline" className="w-full text-xs h-7" onClick={handleAction}>
          {action.label}
        </Button>
      )}
    </div>
  );
}
