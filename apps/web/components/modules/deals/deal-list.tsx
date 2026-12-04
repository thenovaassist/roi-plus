"use client";

import { useRouter } from "next/navigation";
import { useDeals } from "@/hooks/use-deals";
import { DealHealthBadge } from "@/components/modules/deals/deal-health-badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Plus, Handshake } from "lucide-react";
import { formatDistanceToNow } from "@/lib/deals/utils";

export function DealList() {
  const { data: deals, isLoading, error } = useDeals("all");
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="h-16 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load deals: {error.message}
      </div>
    );
  }

  if (!deals || deals.length === 0) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center rounded-lg border border-dashed">
        <Handshake className="mb-3 h-10 w-10 text-muted-foreground/30" />
        <p className="text-sm font-medium text-muted-foreground">No deals yet</p>
        <p className="mt-1 text-xs text-muted-foreground/60">
          Create your first deal to start tracking.
        </p>
        <Button className="mt-4" onClick={() => router.push("/deals/new")}>
          <Plus className="mr-2 h-4 w-4" />
          New Deal
        </Button>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border">
      <table className="w-full">
        <thead>
          <tr className="border-b bg-muted/30">
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Property</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Client</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Type</th>
            <th className="px-4 py-3 text-center text-xs font-medium uppercase tracking-wide text-muted-foreground">Health</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Close Date</th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">Status</th>
          </tr>
        </thead>
        <tbody>
          {deals.map((deal: any) => (
            <tr
              key={deal.id}
              className="cursor-pointer border-b transition-colors hover:bg-muted/20"
              onClick={() => router.push(`/deals/${deal.id}`)}
            >
              <td className="px-4 py-3">
                <div className="font-medium">{deal.property_address}</div>
                <div className="text-xs text-muted-foreground">
                  {[deal.city, deal.state, deal.zip].filter(Boolean).join(", ")}
                </div>
              </td>
              <td className="px-4 py-3 text-sm">
                {deal.client
                  ? `${deal.client.first_name} ${deal.client.last_name ?? ""}`.trim()
                  : "\u2014"}
              </td>
              <td className="px-4 py-3">
                <span className="rounded-md bg-muted px-2 py-0.5 text-xs capitalize">
                  {deal.type}
                </span>
              </td>
              <td className="px-4 py-3 text-center">
                <DealHealthBadge score={deal.health_score} />
              </td>
              <td className="px-4 py-3 text-sm text-muted-foreground">
                {deal.projected_close_date ?? "\u2014"}
              </td>
              <td className="px-4 py-3">
                <span className="rounded-md bg-muted px-2 py-0.5 text-xs capitalize">
                  {deal.status}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
