"use client";

import { useState } from "react";
import { Sparkles, X, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { useInsights, useGenerateInsights } from "@/hooks/use-insights";
import { useRealtimeInsights } from "@/hooks/use-realtime-insights";
import { InsightCard } from "@/components/modules/jarvis/insight-card";
import { JarvisVoice } from "@/components/modules/jarvis/jarvis-voice";
import { cn } from "@/lib/utils";

type SidebarMode = "insights" | "voice";

interface JarvisSidebarProps {
  open: boolean;
  onClose: () => void;
}

export function JarvisSidebar({ open, onClose }: JarvisSidebarProps) {
  const [mode, setMode] = useState<SidebarMode>("insights");
  const { data: insights, isLoading } = useInsights();
  const generateInsights = useGenerateInsights();
  useRealtimeInsights();

  if (!open) return null;

  const criticalInsights = insights?.filter((i) => i.urgency === "critical") ?? [];
  const warningInsights = insights?.filter((i) => i.urgency === "warning") ?? [];
  const infoInsights = insights?.filter((i) => i.urgency === "info") ?? [];

  return (
    <aside className="flex h-screen w-80 flex-col border-l bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary">
            <Sparkles className="h-3.5 w-3.5 text-primary-foreground" />
          </div>
          <span className="text-sm font-semibold">Jarvis</span>
          {insights && insights.length > 0 && (
            <span className="rounded-full bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium text-primary">
              {insights.length}
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7"
            onClick={() => generateInsights.mutate()}
            disabled={generateInsights.isPending}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", generateInsights.isPending && "animate-spin")} />
          </Button>
          <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
            <X className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Mode toggle */}
      <div className="flex border-b">
        <button
          className={cn(
            "flex-1 py-2 text-xs font-medium transition-colors",
            mode === "insights"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground hover:text-foreground"
          )}
          onClick={() => setMode("insights")}
        >
          Insights
        </button>
        <button
          className={cn(
            "flex-1 py-2 text-xs font-medium transition-colors",
            mode === "voice"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground hover:text-foreground"
          )}
          onClick={() => setMode("voice")}
        >
          Voice
        </button>
      </div>

      {mode === "voice" ? (
        /* Voice mode */
        <div className="flex-1">
          <JarvisVoice />
        </div>
      ) : (
        <>
          {/* Insights content */}
          <ScrollArea className="flex-1 p-3">
            {isLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 3 }).map((_, i) => (
                  <Skeleton key={i} className="h-20 w-full rounded-lg" />
                ))}
              </div>
            ) : !insights || insights.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <Sparkles className="mb-3 h-8 w-8 text-muted-foreground/30" />
                <p className="text-sm font-medium text-muted-foreground">All clear</p>
                <p className="mt-1 text-xs text-muted-foreground/60">
                  No issues detected. Click refresh to run a new analysis.
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {criticalInsights.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-destructive">
                      Critical ({criticalInsights.length})
                    </p>
                    {criticalInsights.map((insight) => (
                      <InsightCard key={insight.id} insight={insight} />
                    ))}
                  </div>
                )}
                {warningInsights.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-warning">
                      Warnings ({warningInsights.length})
                    </p>
                    {warningInsights.map((insight) => (
                      <InsightCard key={insight.id} insight={insight} />
                    ))}
                  </div>
                )}
                {infoInsights.length > 0 && (
                  <div className="space-y-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Info ({infoInsights.length})
                    </p>
                    {infoInsights.map((insight) => (
                      <InsightCard key={insight.id} insight={insight} />
                    ))}
                  </div>
                )}
              </div>
            )}
          </ScrollArea>

          {/* Input — placeholder for Phase 4 workflows */}
          <div className="border-t p-3">
            <div className="flex items-center gap-2 rounded-lg border bg-background px-3 py-2">
              <input
                type="text"
                placeholder="Ask Jarvis anything..."
                className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
                disabled
              />
            </div>
            <p className="mt-1 text-center text-[10px] text-muted-foreground/40">
              Natural language commands coming in Phase 4
            </p>
          </div>
        </>
      )}
    </aside>
  );
}
