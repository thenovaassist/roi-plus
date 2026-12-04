"use client";

import { DealHealthBadge } from "@/components/modules/deals/deal-health-badge";
import { formatCurrency, formatDistanceToNow } from "@/lib/deals/utils";
import { Badge } from "@/components/ui/badge";
import type { Database } from "@/types/database";

type Deal = Database["public"]["Tables"]["deals"]["Row"];

interface DealDetailHeaderProps {
  deal: Deal & {
    client?: {
      first_name: string;
      last_name: string | null;
      email: string | null;
      phone: string | null;
    } | null;
  };
}

export function DealDetailHeader({ deal }: DealDetailHeaderProps) {
  return (
    <div className="flex items-start justify-between">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          {deal.property_address}
        </h1>
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          {deal.city && (
            <span>
              {deal.city}, {deal.state} {deal.zip}
            </span>
          )}
          <Badge variant="outline" className="capitalize">
            {deal.type}
          </Badge>
          <Badge variant="outline" className="capitalize">
            {deal.status}
          </Badge>
          {deal.contract_price && (
            <span className="font-medium text-foreground">
              {formatCurrency(deal.contract_price)}
            </span>
          )}
        </div>
        {deal.client && (
          <p className="mt-1 text-base font-medium text-foreground">
            {deal.client.first_name} {deal.client.last_name ?? ""}
          </p>
        )}
      </div>
      <div className="flex items-center gap-4 text-right">
        <div>
          <div className="text-xs text-muted-foreground">Health</div>
          <DealHealthBadge score={deal.health_score ?? 0} size="md" />
        </div>
        <div>
          <div className="text-xs text-muted-foreground">Close</div>
          <div className="text-lg font-semibold">
            {formatDistanceToNow(deal.projected_close_date)}
          </div>
        </div>
      </div>
    </div>
  );
}
