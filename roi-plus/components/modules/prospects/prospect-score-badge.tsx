import { cn } from "@/lib/utils";

interface ProspectScoreBadgeProps {
  score: number;
  size?: "sm" | "md";
}

export function ProspectScoreBadge({ score, size = "sm" }: ProspectScoreBadgeProps) {
  const color =
    score >= 80 ? "bg-success/15 text-success" :
    score >= 50 ? "bg-warning/15 text-warning" :
    score >= 20 ? "bg-muted text-muted-foreground" :
    "bg-destructive/15 text-destructive";

  return (
    <span className={cn(
      "inline-flex items-center justify-center rounded-full font-semibold",
      color,
      size === "sm" ? "h-7 w-7 text-xs" : "h-9 w-9 text-sm"
    )}>
      {score}
    </span>
  );
}
