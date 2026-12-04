interface PortalMilestone {
  label: string;
  milestone_date: string | null;
  status: string;
  sort_order: number;
}

interface ClientPortalViewProps {
  deal: {
    property_address: string;
    city: string | null;
    state: string | null;
    zip: string | null;
    type: string;
    status: string;
    projected_close_date: string | null;
    agent: { full_name: string | null; email: string | null; phone: string | null } | null;
    milestones: PortalMilestone[];
  };
}

export function ClientPortalView({ deal }: ClientPortalViewProps) {
  const completedCount = deal.milestones.filter((m) => m.status === "complete").length;
  const totalCount = deal.milestones.length;
  const progressPct = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  return (
    <div className="mx-auto max-w-xl space-y-8 p-6">
      {/* Header */}
      <div className="text-center">
        <h1 className="text-2xl font-semibold">{deal.property_address}</h1>
        <p className="text-sm text-muted-foreground">
          {[deal.city, deal.state, deal.zip].filter(Boolean).join(", ")}
        </p>
      </div>

      {/* Progress */}
      <div className="space-y-2">
        <div className="flex justify-between text-sm">
          <span className="text-muted-foreground">Progress</span>
          <span className="font-medium">{progressPct}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-muted">
          <div
            className="h-full rounded-full bg-primary transition-all"
            style={{ width: `${progressPct}%` }}
          />
        </div>
        <p className="text-xs text-muted-foreground">
          {completedCount} of {totalCount} milestones complete
        </p>
      </div>

      {/* Close date */}
      {deal.projected_close_date && (
        <div className="rounded-lg border p-4 text-center">
          <div className="text-xs text-muted-foreground">Projected Close</div>
          <div className="mt-1 text-lg font-semibold">
            {new Date(deal.projected_close_date).toLocaleDateString("en-US", {
              month: "long", day: "numeric", year: "numeric",
            })}
          </div>
        </div>
      )}

      {/* Milestones */}
      <div className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Milestones
        </h2>
        {deal.milestones
          .sort((a, b) => a.sort_order - b.sort_order)
          .map((m, i) => (
            <div key={i} className="flex items-center gap-3">
              <div
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs ${
                  m.status === "complete"
                    ? "bg-primary text-primary-foreground"
                    : "border border-border text-muted-foreground"
                }`}
              >
                {m.status === "complete" ? "\u2713" : i + 1}
              </div>
              <div className="flex-1">
                <span className={`text-sm ${m.status === "complete" ? "text-muted-foreground line-through" : "font-medium"}`}>
                  {m.label}
                </span>
              </div>
              {m.milestone_date && (
                <span className="text-xs text-muted-foreground">{m.milestone_date}</span>
              )}
            </div>
          ))}
      </div>

      {/* Agent contact */}
      {deal.agent && (
        <div className="rounded-lg border p-4 text-center">
          <div className="text-xs text-muted-foreground">Your Agent</div>
          <div className="mt-1 font-medium">{deal.agent.full_name ?? "Agent"}</div>
          <div className="mt-1 text-sm text-muted-foreground">
            {deal.agent.email && <span>{deal.agent.email}</span>}
            {deal.agent.email && deal.agent.phone && <span> &middot; </span>}
            {deal.agent.phone && <span>{deal.agent.phone}</span>}
          </div>
        </div>
      )}
    </div>
  );
}
