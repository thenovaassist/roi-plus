"use client";

import { useRouter } from "next/navigation";
import { useDeals } from "@/hooks/use-deals";
import { DealHealthBadge } from "@/components/modules/deals/deal-health-badge";
import { formatDistanceToNow } from "@/lib/deals/utils";
import { Skeleton } from "@/components/ui/skeleton";
import { AlertTriangle } from "lucide-react";

export function DealsAttention() {
  const { data: deals, isLoading } = useDeals("active");
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-14 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  // Filter to deals needing attention (health < 80)
  const attention = (deals ?? [])
    .filter((d: any) => (d.health_score ?? 100) < 80)
    .sort((a: any, b: any) => (a.health_score ?? 100) - (b.health_score ?? 100))
    .slice(0, 5);

  if (attention.length === 0) {
    return (
      <div className="rounded-lg border border-dashed p-6 text-center">
        <p className="text-sm text-muted-foreground">All deals looking healthy. Nice work!</p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5">
      {attention.map((deal: any) => (
        <button
          key={deal.id}
          onClick={() => router.push(`/deals/${deal.id}`)}
          className="flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-muted/30"
        >
          <DealHealthBadge score={deal.health_score ?? 100} />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium truncate">{deal.property_address}</p>
            <p className="text-xs text-muted-foreground">
              {deal.client?.first_name ? `${deal.client.first_name} ${deal.client.last_name ?? ""}`.trim() : ""}
              {deal.projected_close_date ? ` · Closes ${formatDistanceToNow(deal.projected_close_date)}` : ""}
            </p>
          </div>
          {(deal.health_score ?? 100) < 40 && (
            <AlertTriangle className="h-4 w-4 shrink-0 text-destructive" />
          )}
        </button>
      ))}
    </div>
  );
}
