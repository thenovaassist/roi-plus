"use client";

import { useStakeholders, useDeleteStakeholder } from "@/hooks/use-deal";
import { StakeholderForm } from "@/components/modules/deals/stakeholder-form";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Trash2, Mail, Phone } from "lucide-react";

const roleLabels: Record<string, string> = {
  buyer: "Buyer",
  seller: "Seller",
  buyer_agent: "Buyer's Agent",
  seller_agent: "Seller's Agent",
  lender: "Lender",
  title: "Title",
  inspector: "Inspector",
  appraiser: "Appraiser",
  attorney: "Attorney",
  other: "Other",
};

interface StakeholderPanelProps {
  dealId: string;
}

export function StakeholderPanel({ dealId }: StakeholderPanelProps) {
  const { data: stakeholders, isLoading } = useStakeholders(dealId);
  const deleteMutation = useDeleteStakeholder(dealId);

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Stakeholders
        </h2>
        <StakeholderForm dealId={dealId} />
      </div>

      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : !stakeholders || stakeholders.length === 0 ? (
        <p className="py-4 text-center text-xs text-muted-foreground">
          No stakeholders added yet.
        </p>
      ) : (
        <div className="space-y-2">
          {stakeholders.map((s) => (
            <div
              key={s.id}
              className="group flex items-center gap-3 rounded-lg border p-3"
            >
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{s.name}</span>
                  <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground">
                    {roleLabels[s.role] ?? s.role}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground">
                  {s.company && <span>{s.company}</span>}
                  {s.email && (
                    <span className="flex items-center gap-1">
                      <Mail className="h-2.5 w-2.5" />
                      {s.email}
                    </span>
                  )}
                  {s.phone && (
                    <span className="flex items-center gap-1">
                      <Phone className="h-2.5 w-2.5" />
                      {s.phone}
                    </span>
                  )}
                </div>
              </div>
              <Button
                variant="ghost"
                size="icon-xs"
                className="opacity-0 group-hover:opacity-100"
                onClick={() => deleteMutation.mutate(s.id)}
              >
                <Trash2 className="h-3 w-3 text-destructive" />
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
