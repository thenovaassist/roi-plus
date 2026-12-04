"use client";

import { Check, Circle, AlertTriangle, Clock, Calendar, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useCompleteMilestone, useDeleteMilestone } from "@/hooks/use-deal";
import type { Database } from "@/types/database";

type Milestone = Database["public"]["Tables"]["deal_milestones"]["Row"];

interface MilestoneItemProps {
  milestone: Milestone;
  dealId: string;
}

const statusConfig = {
  complete: {
    icon: Check,
    color: "text-success",
    bg: "bg-success/15",
  },
  upcoming: {
    icon: Circle,
    color: "text-muted-foreground",
    bg: "bg-muted",
  },
  overdue: {
    icon: AlertTriangle,
    color: "text-destructive",
    bg: "bg-destructive/15",
  },
  at_risk: {
    icon: Clock,
    color: "text-warning",
    bg: "bg-warning/15",
  },
};

export function MilestoneItem({ milestone, dealId }: MilestoneItemProps) {
  const completeMutation = useCompleteMilestone(dealId);
  const deleteMutation = useDeleteMilestone(dealId);
  const config = statusConfig[milestone.status];
  const Icon = config.icon;

  return (
    <div className="group flex items-start gap-3 py-3">
      {/* Status icon */}
      <div
        className={cn(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-full",
          config.bg
        )}
      >
        <Icon className={cn("h-3.5 w-3.5", config.color)} />
      </div>

      {/* Content */}
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between">
          <span
            className={cn(
              "text-sm font-medium",
              milestone.status === "complete" &&
                "text-muted-foreground line-through"
            )}
          >
            {milestone.label}
          </span>
          <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
            {milestone.status !== "complete" && (
              <Button
                variant="ghost"
                size="icon-xs"
                onClick={() => completeMutation.mutate(milestone.id)}
                disabled={completeMutation.isPending}
              >
                <Check className="h-3 w-3" />
              </Button>
            )}
            {milestone.is_custom && (
              <Button
                variant="ghost"
                size="icon-xs"
                className="text-destructive"
                onClick={() => deleteMutation.mutate(milestone.id)}
                disabled={deleteMutation.isPending}
              >
                <Trash2 className="h-3 w-3" />
              </Button>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          {milestone.milestone_date && (
            <span className="flex items-center gap-1">
              <Calendar className="h-3 w-3" />
              {milestone.milestone_date}
            </span>
          )}
          {milestone.notes && <span>· {milestone.notes}</span>}
        </div>
      </div>
    </div>
  );
}
