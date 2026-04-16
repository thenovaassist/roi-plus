"use client";

import { useRouter } from "next/navigation";
import { ProspectScoreBadge } from "@/components/modules/prospects/prospect-score-badge";
import { Badge } from "@/components/ui/badge";
import { MapPin, Clock } from "lucide-react";

interface ProspectCardProps {
  prospect: {
    id: string;
    owner_first_name: string;
    owner_last_name: string | null;
    property_address: string;
    city: string | null;
    state: string | null;
    prospect_score: number;
    source: string;
    stage: string;
    motivation_signals: string[];
    estimated_value: number | null;
    equity_percent: number | null;
    last_outreach_at: string | null;
    outreach_count: number;
  };
}

const sourceLabels: Record<string, string> = {
  expired: "Expired",
  fsbo: "FSBO",
  pre_foreclosure: "Pre-Foreclosure",
  equity_search: "High Equity",
  absentee: "Absentee",
  manual: "Manual",
  csv: "Import",
};

export function ProspectCard({ prospect }: ProspectCardProps) {
  const router = useRouter();

  return (
    <button
      onClick={() => router.push(`/prospects/${prospect.id}`)}
      className="flex w-full items-center gap-3 rounded-lg border p-3 text-left transition-colors hover:bg-muted/30"
    >
      <ProspectScoreBadge score={prospect.prospect_score} />

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium truncate">
            {prospect.owner_first_name} {prospect.owner_last_name ?? ""}
          </span>
          <Badge variant="outline" className="text-[10px] shrink-0">
            {sourceLabels[prospect.source] ?? prospect.source}
          </Badge>
        </div>
        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <MapPin className="h-3 w-3 shrink-0" />
          <span className="truncate">{prospect.property_address}</span>
          {prospect.city && <span className="shrink-0">{prospect.city}, {prospect.state}</span>}
        </div>
        <div className="mt-0.5 flex items-center gap-2 text-[10px] text-muted-foreground">
          {prospect.estimated_value && (
            <span>${(prospect.estimated_value / 1000).toFixed(0)}K</span>
          )}
          {prospect.equity_percent && (
            <span>{prospect.equity_percent}% equity</span>
          )}
          {prospect.outreach_count > 0 && (
            <span className="flex items-center gap-0.5">
              <Clock className="h-2.5 w-2.5" />
              {prospect.outreach_count}x contacted
            </span>
          )}
        </div>
      </div>

      <Badge variant="outline" className="text-[10px] capitalize shrink-0">
        {prospect.stage}
      </Badge>
    </button>
  );
}
