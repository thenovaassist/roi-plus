"use client";

import { useDeals } from "@/hooks/use-deals";
import { useContacts } from "@/hooks/use-contacts";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatCurrency } from "@/lib/deals/utils";
import { TrendingUp, Handshake, Flame, HeartPulse } from "lucide-react";

export function KpiRow() {
  const { data: deals, isLoading: dealsLoading } = useDeals("active");
  const { data: hotLeads, isLoading: leadsLoading } = useContacts({ stage: "hot" });

  const isLoading = dealsLoading || leadsLoading;

  const pipelineValue = deals?.reduce((sum, d: any) => sum + (d.contract_price ?? 0), 0) ?? 0;
  const activeDealCount = deals?.length ?? 0;
  const closingThisMonth = deals?.filter((d: any) => {
    if (!d.projected_close_date) return false;
    const closeDate = new Date(d.projected_close_date);
    const now = new Date();
    return closeDate.getMonth() === now.getMonth() && closeDate.getFullYear() === now.getFullYear();
  }).length ?? 0;
  const hotLeadCount = hotLeads?.length ?? 0;
  const avgHealth = activeDealCount > 0
    ? Math.round(deals!.reduce((sum, d: any) => sum + (d.health_score ?? 100), 0) / activeDealCount)
    : 0;

  if (isLoading) {
    return (
      <div className="grid grid-cols-4 gap-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-24 rounded-lg" />
        ))}
      </div>
    );
  }

  const kpis = [
    {
      label: "Pipeline Value",
      value: formatCurrency(pipelineValue),
      subtitle: activeDealCount > 0 ? `${activeDealCount} active deals` : "No active deals",
      icon: TrendingUp,
    },
    {
      label: "Active Deals",
      value: String(activeDealCount),
      subtitle: closingThisMonth > 0 ? `${closingThisMonth} closing this month` : "None closing this month",
      icon: Handshake,
    },
    {
      label: "Hot Leads",
      value: String(hotLeadCount),
      subtitle: "Leads in hot stage",
      icon: Flame,
      highlight: hotLeadCount > 0,
    },
    {
      label: "Avg Deal Health",
      value: String(avgHealth),
      subtitle: avgHealth >= 70 ? "All healthy" : "Needs attention",
      icon: HeartPulse,
      progress: avgHealth,
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
      {kpis.map((kpi) => {
        const Icon = kpi.icon;
        return (
          <Card key={kpi.label}>
            <CardContent className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                  {kpi.label}
                </span>
                <Icon className="h-3.5 w-3.5 text-muted-foreground/50" />
              </div>
              <div className="mt-2 text-2xl font-semibold tracking-tight">
                {kpi.highlight ? (
                  <span className="text-primary">{kpi.value}</span>
                ) : (
                  kpi.value
                )}
              </div>
              <p className="mt-0.5 text-xs text-muted-foreground">{kpi.subtitle}</p>
              {kpi.progress !== undefined && (
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted">
                  <div
                    className={`h-full rounded-full transition-all ${
                      kpi.progress >= 70 ? "bg-success" : kpi.progress >= 40 ? "bg-warning" : "bg-destructive"
                    }`}
                    style={{ width: `${kpi.progress}%` }}
                  />
                </div>
              )}
            </CardContent>
          </Card>
        );
      })}
    </div>
  );
}
