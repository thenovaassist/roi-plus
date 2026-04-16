"use client";

import { useOutreachQueue, useApproveOutreach } from "@/hooks/use-prospects";
import { OutreachMessageCard } from "@/components/modules/prospects/outreach-message-card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { CheckCheck, RefreshCw, MessageSquare } from "lucide-react";
import { toast } from "sonner";

export function OutreachQueue() {
  const { data: queue, isLoading, refetch } = useOutreachQueue();
  const approveOutreach = useApproveOutreach();

  async function handleApproveAll() {
    if (!queue) return;
    const drafted = queue.filter((p: any) => p.outreach_status === "drafted");
    let approved = 0;
    for (const prospect of drafted) {
      try {
        await approveOutreach.mutateAsync(prospect.id);
        approved++;
      } catch {
        // continue
      }
    }
    toast.success(`Approved ${approved} messages`);
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-xs text-muted-foreground">
          {queue?.length ?? 0} prospects in outreach queue
        </p>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="mr-2 h-3.5 w-3.5" />
            Refresh
          </Button>
          {queue && queue.filter((p: any) => p.outreach_status === "drafted").length > 0 && (
            <Button size="sm" onClick={handleApproveAll} disabled={approveOutreach.isPending}>
              <CheckCheck className="mr-2 h-3.5 w-3.5" />
              Approve All
            </Button>
          )}
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 w-full rounded-lg" />
          ))}
        </div>
      ) : !queue || queue.length === 0 ? (
        <div className="flex min-h-[200px] flex-col items-center justify-center rounded-lg border border-dashed">
          <MessageSquare className="mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">No outreach queued</p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Score prospects to auto-move high-scorers into outreach, or manually move them.
          </p>
        </div>
      ) : (
        <div className="space-y-2">
          {queue.map((prospect: any) => (
            <OutreachMessageCard key={prospect.id} prospect={prospect} />
          ))}
        </div>
      )}
    </div>
  );
}
