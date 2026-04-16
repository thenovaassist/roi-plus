"use client";

import { useState } from "react";
import { useIntegrations, useDisconnectIntegration } from "@/hooks/use-integrations";
import { IntegrationCard } from "@/components/modules/settings/integration-card";
import { ConnectDialog } from "@/components/modules/settings/connect-dialog";
import { providers, type ProviderConfig } from "@/lib/integrations/providers";
import { Skeleton } from "@/components/ui/skeleton";

export function IntegrationList() {
  const { data: integrations, isLoading } = useIntegrations();
  const disconnectMutation = useDisconnectIntegration();
  const [connectProvider, setConnectProvider] = useState<ProviderConfig | null>(null);

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-20 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  // Group providers by type
  const crmProviders = providers.filter((p) => p.type === "crm");
  const commProviders = providers.filter((p) => p.type === "sms" || p.type === "email");

  function getIntegration(providerId: string) {
    return integrations?.find((i) => i.provider === providerId) as any;
  }

  return (
    <div className="space-y-6">
      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          CRM Connections
        </h3>
        <div className="space-y-2">
          {crmProviders.map((provider) => (
            <IntegrationCard
              key={provider.id}
              provider={provider}
              integration={getIntegration(provider.id)}
              onConnect={() => setConnectProvider(provider)}
              onDisconnect={(id) => disconnectMutation.mutate(id)}
            />
          ))}
        </div>
      </div>

      <div>
        <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Communication
        </h3>
        <div className="space-y-2">
          {commProviders.map((provider) => (
            <IntegrationCard
              key={provider.id}
              provider={provider}
              integration={getIntegration(provider.id)}
              onConnect={() => setConnectProvider(provider)}
              onDisconnect={(id) => disconnectMutation.mutate(id)}
            />
          ))}
        </div>
      </div>

      <ConnectDialog
        provider={connectProvider}
        open={!!connectProvider}
        onOpenChange={(open) => !open && setConnectProvider(null)}
      />
    </div>
  );
}
