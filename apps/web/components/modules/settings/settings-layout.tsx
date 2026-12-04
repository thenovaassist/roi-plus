"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";
import { User, Plug, Sliders, MapPin } from "lucide-react";

const tabs = [
  { id: "profile", label: "Profile", icon: User },
  { id: "markets", label: "Markets", icon: MapPin },
  { id: "integrations", label: "Integrations", icon: Plug },
  { id: "preferences", label: "Preferences", icon: Sliders },
] as const;

type TabId = (typeof tabs)[number]["id"];

interface SettingsLayoutProps {
  children: Record<TabId, React.ReactNode>;
}

export function SettingsLayout({ children }: SettingsLayoutProps) {
  const [activeTab, setActiveTab] = useState<TabId>("integrations");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Manage your account, integrations, and preferences.
        </p>
      </div>

      <div className="flex gap-1 border-b">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={cn(
                "flex items-center gap-2 px-4 py-2.5 text-sm font-medium transition-colors",
                activeTab === tab.id
                  ? "border-b-2 border-primary text-primary"
                  : "text-muted-foreground hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      <div>{children[activeTab]}</div>
    </div>
  );
}
