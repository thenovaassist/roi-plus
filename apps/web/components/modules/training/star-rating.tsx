"use client";

import { Star } from "lucide-react";
import { cn } from "@/lib/utils";

interface StarRatingProps {
  rating: number;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const sizeMap = {
  sm: "h-3.5 w-3.5",
  md: "h-5 w-5",
  lg: "h-7 w-7",
};

const gapMap = {
  sm: "gap-0.5",
  md: "gap-1",
  lg: "gap-1.5",
};

export function StarRating({ rating, size = "md", className }: StarRatingProps) {
  const clamped = Math.min(5, Math.max(0, rating));
  const fullStars = Math.floor(clamped);
  const hasHalf = clamped - fullStars >= 0.25 && clamped - fullStars < 0.75;
  const adjustedFull = clamped - fullStars >= 0.75 ? fullStars + 1 : fullStars;
  const emptyStars = 5 - adjustedFull - (hasHalf ? 1 : 0);

  return (
    <div className={cn("flex items-center", gapMap[size], className)}>
      {/* Filled stars */}
      {Array.from({ length: adjustedFull }).map((_, i) => (
        <Star
          key={`full-${i}`}
          className={cn(sizeMap[size], "fill-primary text-primary")}
        />
      ))}

      {/* Half star */}
      {hasHalf && (
        <div className={cn("relative", sizeMap[size])}>
          <Star className={cn(sizeMap[size], "absolute inset-0 text-muted-foreground/25")} />
          <div className="absolute inset-0 overflow-hidden" style={{ width: "50%" }}>
            <Star className={cn(sizeMap[size], "fill-primary text-primary")} />
          </div>
        </div>
      )}

      {/* Empty stars */}
      {Array.from({ length: Math.max(0, emptyStars) }).map((_, i) => (
        <Star
          key={`empty-${i}`}
          className={cn(sizeMap[size], "text-muted-foreground/25")}
        />
      ))}
    </div>
  );
}
