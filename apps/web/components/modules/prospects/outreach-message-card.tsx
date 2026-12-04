"use client";

import { useRouter } from "next/navigation";
import { useApproveOutreach, useUpdateProspect } from "@/hooks/use-prospects";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Check, Pencil, SkipForward } from "lucide-react";

interface OutreachMessageCardProps {
  prospect: {
    id: string;
    owner_first_name: string;
    owner_last_name: string | null;
    property_address: string;
    prospect_score: number;
    outreach_status: string | null;
    drafted_message: string | null;
  };
}

export function OutreachMessageCard({ prospect }: OutreachMessageCardProps) {
  const router = useRouter();
  const approveOutreach = useApproveOutreach();
  const updateProspect = useUpdateProspect();

  const isDrafted = prospect.outreach_status === "drafted";

  return (
    <div className="rounded-lg border p-4 space-y-3">
      <div className="flex items-center justify-between">
        <button
          onClick={() => router.push(`/prospects/${prospect.id}`)}
          className="text-left hover:underline"
        >
          <span className="text-sm font-medium">
            {prospect.owner_first_name} {prospect.owner_last_name ?? ""}
          </span>
          <span className="ml-2 text-xs text-muted-foreground">
            {prospect.property_address}
          </span>
        </button>
        <Badge variant="outline" className="text-[10px] capitalize">
          {prospect.outreach_status ?? "pending"}
        </Badge>
      </div>

      {prospect.drafted_message && (
        <p className="rounded-md bg-muted/50 p-3 text-sm">{prospect.drafted_message}</p>
      )}

      {isDrafted && (
        <div className="flex gap-2">
          <Button
            size="sm"
            onClick={() => approveOutreach.mutate(prospect.id)}
            disabled={approveOutreach.isPending}
          >
            <Check className="mr-1.5 h-3.5 w-3.5" />
            Approve
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => router.push(`/prospects/${prospect.id}`)}
          >
            <Pencil className="mr-1.5 h-3.5 w-3.5" />
            Edit
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => updateProspect.mutate({ id: prospect.id, input: { outreach_status: "pending" } })}
            disabled={updateProspect.isPending}
          >
            <SkipForward className="mr-1.5 h-3.5 w-3.5" />
            Skip
          </Button>
        </div>
      )}
    </div>
  );
}
