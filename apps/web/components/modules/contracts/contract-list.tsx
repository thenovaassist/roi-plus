"use client";

import { useRouter } from "next/navigation";
import { useContractDocuments } from "@/hooks/use-contracts";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { FileText, Plus } from "lucide-react";
import { cn } from "@/lib/utils";

const statusConfig: Record<string, { label: string; className: string }> = {
  draft: { label: "Draft", className: "bg-muted text-muted-foreground" },
  sent: { label: "Sent", className: "bg-blue-500/10 text-blue-600" },
  partially_signed: {
    label: "Partially Signed",
    className: "bg-amber-500/10 text-amber-600",
  },
  executed: { label: "Executed", className: "bg-emerald-500/10 text-emerald-600" },
  cancelled: {
    label: "Cancelled",
    className: "bg-destructive/10 text-destructive",
  },
  expired: { label: "Expired", className: "bg-muted text-muted-foreground" },
};

export function ContractList({ dealId }: { dealId?: string }) {
  const { data: contracts, isLoading, error } = useContractDocuments(dealId);
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-16 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load contracts: {error.message}
      </div>
    );
  }

  if (!contracts || contracts.length === 0) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center rounded-lg border border-dashed">
        <FileText className="mb-3 h-10 w-10 text-muted-foreground/30" />
        <p className="text-sm font-medium text-muted-foreground">
          No contracts yet
        </p>
        <p className="mt-1 text-xs text-muted-foreground/60">
          Create your first contract to get started.
        </p>
        <Button
          className="mt-4"
          onClick={() => router.push("/contracts/new")}
        >
          <Plus className="mr-2 h-4 w-4" />
          New Contract
        </Button>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border">
      <table className="w-full">
        <thead>
          <tr className="border-b bg-muted/30">
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Title
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Template
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Status
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Date
            </th>
          </tr>
        </thead>
        <tbody>
          {contracts.map((doc: any) => {
            const status = statusConfig[doc.status] ?? statusConfig.draft;
            return (
              <tr
                key={doc.id}
                className="cursor-pointer border-b transition-colors hover:bg-muted/20"
                onClick={() => router.push(`/contracts/${doc.id}`)}
              >
                <td className="px-4 py-3">
                  <div className="font-medium">{doc.title}</div>
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {doc.template_id}
                </td>
                <td className="px-4 py-3">
                  <Badge
                    variant="secondary"
                    className={cn(status.className)}
                  >
                    {status.label}
                  </Badge>
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {new Date(doc.created_at).toLocaleDateString()}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
