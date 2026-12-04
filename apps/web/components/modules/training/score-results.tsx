"use client";

import Link from "next/link";
import { StarRating } from "@/components/modules/training/star-rating";
import { CategoryScores } from "@/components/modules/training/category-scores";
import { FeedbackSection } from "@/components/modules/training/feedback-section";
import { Button } from "@/components/ui/button";
import { RotateCcw, ArrowLeft } from "lucide-react";

interface ScoreResultsProps {
  session: {
    id: string;
    scenario_id: string | null;
    overall_stars: number;
    connection_stars: number;
    discovery_stars: number;
    presentation_stars: number;
    close_stars: number;
    feedback_positive: string | null;
    feedback_improve: string | null;
    feedback_encourage: string | null;
    top_moments: string[] | null;
    scenario_title: string;
    duration_seconds: number | null;
  };
}

export function ScoreResults({ session }: ScoreResultsProps) {
  const minutes = session.duration_seconds
    ? Math.floor(session.duration_seconds / 60)
    : 0;
  const seconds = session.duration_seconds
    ? session.duration_seconds % 60
    : 0;

  return (
    <div className="mx-auto max-w-2xl space-y-8">
      {/* Overall score */}
      <div className="text-center">
        <h2 className="mb-1 text-lg font-semibold">{session.scenario_title}</h2>
        {session.duration_seconds != null && session.duration_seconds > 0 && (
          <p className="mb-4 text-xs text-muted-foreground">
            Session: {minutes}m {seconds.toString().padStart(2, "0")}s
          </p>
        )}
        <div className="flex flex-col items-center gap-2">
          <StarRating rating={session.overall_stars} size="lg" />
          <span className="text-2xl font-bold tabular-nums">
            {session.overall_stars.toFixed(1)}
          </span>
          <span className="text-xs text-muted-foreground">Overall Score</span>
        </div>
      </div>

      {/* Category breakdown */}
      <div className="rounded-lg border p-4">
        <h3 className="mb-3 text-sm font-medium">Category Breakdown</h3>
        <CategoryScores
          connection={session.connection_stars}
          discovery={session.discovery_stars}
          presentation={session.presentation_stars}
          close={session.close_stars}
        />
      </div>

      {/* Feedback */}
      <FeedbackSection
        positive={session.feedback_positive}
        improve={session.feedback_improve}
        encourage={session.feedback_encourage}
        topMoments={session.top_moments}
      />

      {/* Actions */}
      <div className="flex items-center justify-center gap-3">
        {session.scenario_id && (
          <Link href={`/training/session/${session.scenario_id}`}>
            <Button variant="outline">
              <RotateCcw className="mr-2 h-4 w-4" />
              Try Again
            </Button>
          </Link>
        )}
        <Link href="/training">
          <Button>
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Library
          </Button>
        </Link>
      </div>
    </div>
  );
}
