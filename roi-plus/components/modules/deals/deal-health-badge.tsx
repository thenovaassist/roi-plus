import { cn } from "@/lib/utils";

interface DealHealthBadgeProps {
  score: number;
  size?: "sm" | "md";
}

export function DealHealthBadge({ score, size = "sm" }: DealHealthBadgeProps) {
  const color =
    score >= 70
      ? "bg-success/15 text-success"
      : score >= 40
        ? "bg-warning/15 text-warning"
        : "bg-destructive/15 text-destructive";

  return (
    <span
      className={cn(
        "inline-flex items-center justify-center rounded-full font-semibold",
        color,
        size === "sm" ? "h-7 w-7 text-xs" : "h-9 w-9 text-sm"
      )}
    >
      {score}
    </span>
  );
}
