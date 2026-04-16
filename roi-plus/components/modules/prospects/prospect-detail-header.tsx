"use client";

import { ProspectScoreBadge } from "@/components/modules/prospects/prospect-score-badge";
import { Badge } from "@/components/ui/badge";

interface ProspectDetailHeaderProps {
  prospect: {
    owner_first_name: string;
    owner_last_name: string | null;
    property_address: string;
    city: string | null;
    state: string | null;
    zip: string | null;
    prospect_score: number;
    stage: string;
    source: string;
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

export function ProspectDetailHeader({ prospect }: ProspectDetailHeaderProps) {
  return (
    <div className="flex items-start justify-between">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">
          {prospect.owner_first_name} {prospect.owner_last_name ?? ""}
        </h1>
        <div className="flex items-center gap-3 text-sm text-muted-foreground">
          <span>{prospect.property_address}</span>
          {prospect.city && (
            <span>
              {prospect.city}, {prospect.state} {prospect.zip}
            </span>
          )}
          <Badge variant="outline" className="capitalize">
            {prospect.stage}
          </Badge>
          <Badge variant="outline">
            {sourceLabels[prospect.source] ?? prospect.source}
          </Badge>
        </div>
      </div>
      <div className="text-right">
        <div className="text-xs text-muted-foreground">Score</div>
        <ProspectScoreBadge score={prospect.prospect_score} size="md" />
      </div>
    </div>
  );
}
