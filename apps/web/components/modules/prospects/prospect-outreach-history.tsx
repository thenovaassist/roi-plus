"use client";

import { useProspectOutreach } from "@/hooks/use-prospect";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ArrowUpRight, ArrowDownLeft } from "lucide-react";

interface ProspectOutreachHistoryProps {
  prospectId: string;
}

const channelLabels: Record<string, string> = {
  text: "Text",
  email: "Email",
  call: "Call",
};

export function ProspectOutreachHistory({ prospectId }: ProspectOutreachHistoryProps) {
  const { data: outreach, isLoading } = useProspectOutreach(prospectId);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">Outreach History</CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="max-h-[400px]">
          {isLoading ? (
            <div className="space-y-2">
              {Array.from({ length: 3 }).map((_, i) => (
                <Skeleton key={i} className="h-10 w-full" />
              ))}
            </div>
          ) : !outreach || outreach.length === 0 ? (
            <p className="py-4 text-center text-xs text-muted-foreground">
              No outreach activity yet.
            </p>
          ) : (
            <div className="divide-y">
              {outreach.map((entry) => {
                const DirectionIcon = entry.direction === "outbound" ? ArrowUpRight : ArrowDownLeft;
                const timeStr = new Date(entry.created_at).toLocaleString("en-US", {
                  month: "short",
                  day: "numeric",
                  hour: "numeric",
                  minute: "2-digit",
                });

                return (
                  <div key={entry.id} className="flex gap-3 py-2">
                    <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-muted">
                      <DirectionIcon className="h-3 w-3 text-muted-foreground" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <Badge variant="outline" className="text-[10px]">
                          {channelLabels[entry.channel] ?? entry.channel}
                        </Badge>
                        <span className="text-[10px] text-muted-foreground">{timeStr}</span>
                        {entry.response_intent && (
                          <Badge variant="outline" className="text-[10px] capitalize">
                            {entry.response_intent}
                          </Badge>
                        )}
                      </div>
                      <p className="mt-0.5 text-sm">{entry.content}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </ScrollArea>
      </CardContent>
    </Card>
  );
}
