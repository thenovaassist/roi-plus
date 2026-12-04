"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { useProspect } from "@/hooks/use-prospect";
import { useUpdateProspect, useArchiveProspect, useConvertProspect } from "@/hooks/use-prospects";
import { ProspectDetailHeader } from "@/components/modules/prospects/prospect-detail-header";
import { ProspectPropertyCard } from "@/components/modules/prospects/prospect-property-card";
import { ProspectOutreachHistory } from "@/components/modules/prospects/prospect-outreach-history";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ArrowLeft, Send, ArrowRight, UserCheck, Archive, Sparkles } from "lucide-react";

const stageOrder = ["new", "researching", "outreach", "responded", "appointment", "converting"] as const;

export default function ProspectDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data: prospect, isLoading, error } = useProspect(id);
  const router = useRouter();
  const updateProspect = useUpdateProspect();
  const archiveProspect = useArchiveProspect();
  const convertProspect = useConvertProspect();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-20 w-full" />
        <div className="grid gap-6 md:grid-cols-2">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-48 w-full" />
        </div>
      </div>
    );
  }

  if (error || !prospect) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" size="sm" onClick={() => router.push("/prospects")}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Prospects
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Prospect not found"}
        </div>
      </div>
    );
  }

  const currentStageIndex = stageOrder.indexOf(prospect.stage as any);
  const nextStage = currentStageIndex >= 0 && currentStageIndex < stageOrder.length - 1
    ? stageOrder[currentStageIndex + 1]
    : null;

  function handleMoveStage() {
    if (!nextStage) return;
    updateProspect.mutate({ id, input: { stage: nextStage } });
  }

  return (
    <div className="space-y-6">
      <Button variant="ghost" size="sm" onClick={() => router.push("/prospects")}>
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Prospects
      </Button>

      <ProspectDetailHeader prospect={prospect as any} />

      {/* Motivation signals */}
      {prospect.motivation_signals && prospect.motivation_signals.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {prospect.motivation_signals.map((signal: string) => (
            <Badge key={signal} variant="outline" className="text-xs">
              {signal}
            </Badge>
          ))}
        </div>
      )}

      {/* AI Summary */}
      {prospect.ai_summary && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm">
              <Sparkles className="h-4 w-4" />
              AI Summary
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">{prospect.ai_summary}</p>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 md:grid-cols-2">
        {/* Property data */}
        <ProspectPropertyCard prospect={prospect as any} />

        {/* Outreach history */}
        <ProspectOutreachHistory prospectId={id} />
      </div>

      {/* Action buttons */}
      <div className="flex flex-wrap gap-2 border-t pt-4">
        {prospect.owner_phone && (
          <Button variant="outline" size="sm">
            <Send className="mr-2 h-3.5 w-3.5" />
            Send Message
          </Button>
        )}
        {nextStage && (
          <Button
            variant="outline"
            size="sm"
            onClick={handleMoveStage}
            disabled={updateProspect.isPending}
          >
            <ArrowRight className="mr-2 h-3.5 w-3.5" />
            Move to {nextStage}
          </Button>
        )}
        <Button
          variant="outline"
          size="sm"
          onClick={() => convertProspect.mutate(id)}
          disabled={convertProspect.isPending}
        >
          <UserCheck className="mr-2 h-3.5 w-3.5" />
          Convert to Contact
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => archiveProspect.mutate(id)}
          disabled={archiveProspect.isPending}
          className="text-muted-foreground"
        >
          <Archive className="mr-2 h-3.5 w-3.5" />
          Archive
        </Button>
      </div>
    </div>
  );
}
