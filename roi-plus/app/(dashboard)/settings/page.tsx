"use client";

import { SettingsLayout } from "@/components/modules/settings/settings-layout";
import { ProfileForm } from "@/components/modules/settings/profile-form";
import { BrandingForm } from "@/components/modules/settings/branding-form";
import { IntegrationList } from "@/components/modules/settings/integration-list";
import { CsvImport } from "@/components/modules/settings/csv-import";
import { MarketList } from "@/components/modules/markets/market-list";

export default function SettingsPage() {
  return (
    <SettingsLayout>
      {{
        profile: (
          <div className="space-y-6">
            <ProfileForm />
            <BrandingForm />
          </div>
        ),
        markets: <MarketList />,
        integrations: (
          <div className="space-y-8">
            <IntegrationList />
            <CsvImport />
          </div>
        ),
        preferences: (
          <div className="rounded-lg border border-dashed p-8 text-center">
            <p className="text-sm text-muted-foreground">
              Notification preferences, timezone, and display settings coming soon.
            </p>
          </div>
        ),
      }}
    </SettingsLayout>
  );
}
