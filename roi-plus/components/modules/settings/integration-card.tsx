"use client";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  Users, MessageSquare, Mail, Database, Calendar,
  CheckCircle, XCircle, AlertCircle, Loader2,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { ProviderConfig } from "@/lib/integrations/providers";

const iconMap: Record<string, React.ElementType> = {
  Users, MessageSquare, Mail, Database, Calendar,
};

const statusConfig = {
  connected: { label: "Connected", color: "bg-success/15 text-success", icon: CheckCircle },
  error: { label: "Error", color: "bg-destructive/15 text-destructive", icon: AlertCircle },
  disconnected: { label: "Not connected", color: "bg-muted text-muted-foreground", icon: XCircle },
  syncing: { label: "Syncing...", color: "bg-primary/15 text-primary", icon: Loader2 },
};

interface IntegrationCardProps {
  provider: ProviderConfig;
  integration?: {
    id: string;
    status: "connected" | "error" | "disconnected" | "syncing";
    last_sync_at: string | null;
    error_detail: string | null;
  };
  onConnect: () => void;
  onDisconnect: (id: string) => void;
}

export function IntegrationCard({ provider, integration, onConnect, onDisconnect }: IntegrationCardProps) {
  const Icon = iconMap[provider.icon] ?? Database;
  const status = integration?.status ?? "disconnected";
  const statusCfg = statusConfig[status];
  const StatusIcon = statusCfg.icon;

  return (
    <div className="flex items-center gap-4 rounded-lg border p-4 transition-colors hover:bg-muted/20">
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-muted">
        <Icon className="h-5 w-5 text-muted-foreground" />
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium">{provider.name}</span>
          {provider.comingSoon && (
            <Badge variant="outline" className="text-[10px]">Coming soon</Badge>
          )}
        </div>
        <p className="text-xs text-muted-foreground">{provider.description}</p>
        {integration?.last_sync_at && status === "connected" && (
          <p className="mt-0.5 text-[10px] text-muted-foreground">
            Last sync: {new Date(integration.last_sync_at).toLocaleDateString()}
          </p>
        )}
        {integration?.error_detail && status === "error" && (
          <p className="mt-0.5 text-[10px] text-destructive">{integration.error_detail}</p>
        )}
      </div>

      <div className="flex items-center gap-2">
        <div className={cn("flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium", statusCfg.color)}>
          <StatusIcon className={cn("h-3 w-3", status === "syncing" && "animate-spin")} />
          {statusCfg.label}
        </div>

        {status === "connected" || status === "error" ? (
          <Button
            variant="outline"
            size="sm"
            className="text-xs"
            onClick={() => integration && onDisconnect(integration.id)}
          >
            Disconnect
          </Button>
        ) : !provider.comingSoon ? (
          <Button size="sm" className="text-xs" onClick={onConnect}>
            Connect
          </Button>
        ) : null}
      </div>
    </div>
  );
}
