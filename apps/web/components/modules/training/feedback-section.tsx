"use client";

import { Trophy, TrendingUp, Rocket, Quote } from "lucide-react";
import { cn } from "@/lib/utils";

interface FeedbackSectionProps {
  positive: string | null;
  improve: string | null;
  encourage: string | null;
  topMoments: string[] | null;
}

const sections = [
  {
    key: "positive" as const,
    title: "What you crushed",
    icon: Trophy,
    accent: "text-emerald-500",
    bg: "bg-emerald-500/5",
    border: "border-emerald-500/10",
  },
  {
    key: "improve" as const,
    title: "Level up",
    icon: TrendingUp,
    accent: "text-primary",
    bg: "bg-primary/5",
    border: "border-primary/10",
  },
  {
    key: "encourage" as const,
    title: "Keep going",
    icon: Rocket,
    accent: "text-blue-500",
    bg: "bg-blue-500/5",
    border: "border-blue-500/10",
  },
];

export function FeedbackSection({
  positive,
  improve,
  encourage,
  topMoments,
}: FeedbackSectionProps) {
  const feedbackMap = { positive, improve, encourage };

  return (
    <div className="space-y-4">
      {sections.map((section) => {
        const text = feedbackMap[section.key];
        if (!text) return null;
        const Icon = section.icon;

        return (
          <div
            key={section.key}
            className={cn(
              "rounded-lg border p-4",
              section.bg,
              section.border
            )}
          >
            <div className="mb-2 flex items-center gap-2">
              <Icon className={cn("h-4 w-4", section.accent)} />
              <h4 className={cn("text-sm font-medium", section.accent)}>
                {section.title}
              </h4>
            </div>
            <p className="text-sm leading-relaxed text-foreground/80">
              {text}
            </p>
          </div>
        );
      })}

      {/* Top moments */}
      {topMoments && topMoments.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2">
            <Quote className="h-4 w-4 text-muted-foreground" />
            <h4 className="text-sm font-medium text-muted-foreground">
              Top moments
            </h4>
          </div>
          <div className="space-y-2">
            {topMoments.map((moment, i) => (
              <blockquote
                key={i}
                className="border-l-2 border-primary/30 pl-3 text-sm italic text-foreground/70"
              >
                &ldquo;{moment}&rdquo;
              </blockquote>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
