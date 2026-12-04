"use client";

import { useMemo, useState } from "react";
import { useScenarios } from "@/hooks/use-scenarios";
import { ScenarioCard } from "@/components/modules/training/scenario-card";
import { ScenarioFilters } from "@/components/modules/training/scenario-filters";
import { Skeleton } from "@/components/ui/skeleton";
import { Input } from "@/components/ui/input";
import { Search, GraduationCap } from "lucide-react";

export function ScenarioGrid() {
  const [type, setType] = useState("all");
  const [difficulty, setDifficulty] = useState("all");
  const [search, setSearch] = useState("");

  const { data: scenarios, isLoading } = useScenarios({
    type: type !== "all" ? type : undefined,
    difficulty: difficulty !== "all" ? difficulty : undefined,
  });

  const filtered = useMemo(() => {
    if (!scenarios) return [];
    if (!search) return scenarios;
    const q = search.toLowerCase();
    return scenarios.filter(
      (s: any) =>
        s.title.toLowerCase().includes(q) ||
        s.persona_name.toLowerCase().includes(q) ||
        s.description.toLowerCase().includes(q)
    );
  }, [scenarios, search]);

  return (
    <div className="space-y-4">
      {/* Search */}
      <div className="relative">
        <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search scenarios..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {/* Filters */}
      <ScenarioFilters
        type={type}
        difficulty={difficulty}
        onTypeChange={setType}
        onDifficultyChange={setDifficulty}
      />

      {/* Grid */}
      {isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 9 }).map((_, i) => (
            <Skeleton key={i} className="h-36 w-full rounded-xl" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="flex min-h-[300px] flex-col items-center justify-center rounded-lg border border-dashed">
          <GraduationCap className="mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            No scenarios found
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Try adjusting your filters or search.
          </p>
        </div>
      ) : (
        <div className="space-y-1.5">
          <p className="text-xs text-muted-foreground">
            {filtered.length} scenario{filtered.length !== 1 ? "s" : ""}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((scenario: any) => (
              <ScenarioCard key={scenario.id} scenario={scenario} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
