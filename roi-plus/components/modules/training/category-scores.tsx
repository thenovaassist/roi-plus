"use client";

import { StarRating } from "@/components/modules/training/star-rating";

interface CategoryScoresProps {
  connection: number;
  discovery: number;
  presentation: number;
  close: number;
}

const categories = [
  { key: "connection" as const, label: "Connection" },
  { key: "discovery" as const, label: "Discovery" },
  { key: "presentation" as const, label: "Presentation" },
  { key: "close" as const, label: "Close" },
];

export function CategoryScores({
  connection,
  discovery,
  presentation,
  close,
}: CategoryScoresProps) {
  const scores = { connection, discovery, presentation, close };

  return (
    <div className="space-y-3">
      {categories.map((cat) => (
        <div key={cat.key} className="flex items-center justify-between">
          <span className="text-sm text-muted-foreground">{cat.label}</span>
          <div className="flex items-center gap-2">
            <StarRating rating={scores[cat.key]} size="sm" />
            <span className="w-8 text-right text-sm font-medium tabular-nums">
              {scores[cat.key].toFixed(1)}
            </span>
          </div>
        </div>
      ))}
    </div>
  );
}
