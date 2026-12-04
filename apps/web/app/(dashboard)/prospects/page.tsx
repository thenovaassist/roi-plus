"use client";

import { useState } from "react";
import Link from "next/link";
import { ProspectList } from "@/components/modules/prospects/prospect-list";
import { OutreachQueue } from "@/components/modules/prospects/outreach-queue";
import { Button } from "@/components/ui/button";
import { Plus, Search } from "lucide-react";
import { cn } from "@/lib/utils";

const tabs = [
  { value: "pipeline", label: "Pipeline" },
  { value: "outreach", label: "Outreach Queue" },
] as const;

type Tab = (typeof tabs)[number]["value"];

export default function ProspectsPage() {
  const [activeTab, setActiveTab] = useState<Tab>("pipeline");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Prospects</h1>
          <p className="text-sm text-muted-foreground">
            Discover motivated sellers and manage your outreach pipeline.
          </p>
        </div>
        <Link href="/prospects/find">
          <Button>
            <Search className="mr-2 h-4 w-4" />
            Find Prospects
          </Button>
        </Link>
      </div>

      {/* Tab bar */}
      <div className="flex gap-1 border-b">
        {tabs.map((tab) => (
          <button
            key={tab.value}
            onClick={() => setActiveTab(tab.value)}
            className={cn(
              "px-4 py-2 text-sm font-medium transition-colors",
              activeTab === tab.value
                ? "border-b-2 border-primary text-foreground"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === "pipeline" ? <ProspectList /> : <OutreachQueue />}
    </div>
  );
}
