"use client";

import { useState } from "react";
import { useProspects } from "@/hooks/use-prospects";
import { ProspectCard } from "@/components/modules/prospects/prospect-card";
import { ProspectFilters } from "@/components/modules/prospects/prospect-filters";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import { Search, Users } from "lucide-react";

export function ProspectList() {
  const [stage, setStage] = useState("all");
  const [source, setSource] = useState("all");
  const [search, setSearch] = useState("");

  const { data: prospects, isLoading } = useProspects({
    stage: stage !== "all" ? stage : undefined,
    source: source !== "all" ? source : undefined,
    search: search || undefined,
  });

  return (
    <div className="space-y-4">
      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search by name or address..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* Filters */}
      <ProspectFilters
        stage={stage}
        source={source}
        onStageChange={setStage}
        onSourceChange={setSource}
      />

      {/* List */}
      {isLoading ? (
        <div className="space-y-2">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-20 w-full rounded-lg" />
          ))}
        </div>
      ) : !prospects || prospects.length === 0 ? (
        <div className="flex min-h-[300px] flex-col items-center justify-center rounded-lg border border-dashed">
          <Users className="mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">No prospects found</p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Add prospects manually, import a CSV, or connect a data source.
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          <p className="text-xs text-muted-foreground">{prospects.length} prospects</p>
          {prospects.map((prospect: any) => (
            <ProspectCard key={prospect.id} prospect={prospect} />
          ))}
        </div>
      )}
    </div>
  );
}
