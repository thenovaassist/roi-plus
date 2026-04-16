"use client";

import { useRouter } from "next/navigation";
import { OutreachQueue } from "@/components/modules/prospects/outreach-queue";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";
import { useProspectStats } from "@/hooks/use-prospects";

export default function OutreachPage() {
  const router = useRouter();
  const { data: stats } = useProspectStats();

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" onClick={() => router.push("/prospects")}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Outreach Queue</h1>
          <p className="text-sm text-muted-foreground">
            Review and approve drafted messages before they send.
          </p>
        </div>
      </div>

      {stats && (
        <div className="flex gap-4 text-sm">
          <div className="rounded-lg border px-4 py-2">
            <span className="text-muted-foreground">In Queue</span>
            <span className="ml-2 font-semibold">{stats.inQueue}</span>
          </div>
          <div className="rounded-lg border px-4 py-2">
            <span className="text-muted-foreground">Total Prospects</span>
            <span className="ml-2 font-semibold">{stats.total}</span>
          </div>
          <div className="rounded-lg border px-4 py-2">
            <span className="text-muted-foreground">Avg Score</span>
            <span className="ml-2 font-semibold">{stats.avgScore}</span>
          </div>
        </div>
      )}

      <OutreachQueue />
    </div>
  );
}
