"use client";

import { useMemo } from "react";
import { cn } from "@/lib/utils";
import { Lightbulb, CheckCircle2, Target, BookOpen } from "lucide-react";

interface CoachingTipsProps {
  scenario: {
    focus_areas: string[];
    success_criteria: string;
    scenario_type: string;
    persona_name: string;
  };
  transcript: Array<{ role: "user" | "agent"; text: string }>;
  elapsed: number;
}

const SCENARIO_TIPS: Record<string, string[]> = {
  listing: [
    "Lead with empathy -- discover their pain",
    "Present your value before discussing terms",
    "Ask for the listing with confidence",
    "Use comparable sales to anchor expectations",
  ],
  buyer: [
    "Qualify their timeline early",
    "Understand needs before showing properties",
    "Build confidence in the process",
    "Schedule the next step before hanging up",
  ],
  wholesaling: [
    "Lead with empathy -- never mention foreclosure first",
    "Explore all their options genuinely",
    "Present cash offer as one solution, not the only one",
    "Be transparent about the process",
  ],
  prospecting: [
    "Pattern interrupt within 10 seconds",
    "Earn permission to continue the conversation",
    "Ask one great question to create curiosity",
    "Book the appointment -- don't oversell on the call",
  ],
  difficult: [
    "Let them vent -- don't interrupt",
    "Validate their feelings sincerely",
    "Wait for calm before addressing the issue",
    "Offer a concrete next step forward",
  ],
  objection: [
    "Acknowledge the objection without being defensive",
    "Ask questions to understand the real concern",
    "Reframe with value, not discounts",
    "Confirm resolution before moving on",
  ],
};

function getLiveCoachingTip(
  transcript: CoachingTipsProps["transcript"],
  scenario: CoachingTipsProps["scenario"],
  elapsed: number
): { text: string; type: "coaching" | "positive" } | null {
  const userEntries = transcript.filter((t) => t.role === "user");
  const agentEntries = transcript.filter((t) => t.role === "agent");
  const lastAgentText =
    agentEntries[agentEntries.length - 1]?.text?.toLowerCase() ?? "";

  if (userEntries.length < 1) return null;

  // Check word counts
  const userWordCount = userEntries.reduce(
    (sum, e) => sum + e.text.split(" ").length,
    0
  );
  const agentWordCount = agentEntries.reduce(
    (sum, e) => sum + e.text.split(" ").length,
    0
  );

  // Tip: "Not interested" or resistance
  if (
    lastAgentText.includes("not interested") ||
    lastAgentText.includes("no thanks") ||
    lastAgentText.includes("don't need")
  ) {
    return {
      text: "Resistance! Don't push harder. Try curiosity: 'I totally respect that -- just curious, what would need to change for you to consider selling?'",
      type: "coaching",
    };
  }

  // Tip: Emotional response from prospect
  const emotionalWords = [
    "frustrated",
    "angry",
    "scared",
    "worried",
    "upset",
    "stressed",
    "nervous",
    "afraid",
  ];
  if (emotionalWords.some((w) => lastAgentText.includes(w))) {
    return {
      text: "They're expressing emotion. Acknowledge it: 'I completely understand how you feel.'",
      type: "coaching",
    };
  }

  // Tip: Price/commission mentioned
  if (
    lastAgentText.includes("commission") ||
    lastAgentText.includes("cheaper") ||
    lastAgentText.includes("less") ||
    lastAgentText.includes("price")
  ) {
    return {
      text: "Commission objection! Don't drop your rate. Show your VALUE: 'Here's what my clients net compared to discount agents...'",
      type: "coaching",
    };
  }

  // Tip: Agent talking too much
  if (userEntries.length > 2 && userWordCount > agentWordCount * 1.5) {
    return {
      text: "You're talking more than them. Try pausing and letting them share more.",
      type: "coaching",
    };
  }

  // Tip: No questions asked recently
  const recentUserTexts = userEntries.slice(-2).map((e) => e.text);
  const hasQuestion = recentUserTexts.some((t) => t.includes("?"));
  if (userEntries.length > 2 && !hasQuestion) {
    return {
      text: "Try asking an open-ended question: 'What's most important to you in this process?'",
      type: "coaching",
    };
  }

  // Tip: Time-based -- transition to close
  if (elapsed > 180 && userEntries.length > 4) {
    const hasCloseAttempt = userEntries.some(
      (e) =>
        e.text.toLowerCase().includes("appointment") ||
        e.text.toLowerCase().includes("meet") ||
        e.text.toLowerCase().includes("schedule") ||
        e.text.toLowerCase().includes("when can")
    );
    if (!hasCloseAttempt) {
      return {
        text: "3+ minutes in -- consider transitioning: 'Would it be helpful if we set a time to discuss this in person?'",
        type: "coaching",
      };
    }
  }

  // Tip: Good rapport detected
  if (
    lastAgentText.includes("thank") ||
    lastAgentText.includes("that's a good") ||
    lastAgentText.includes("tell me more")
  ) {
    return {
      text: "Good rapport! They're opening up. Keep asking questions.",
      type: "positive",
    };
  }

  return null;
}

export function CoachingTips({
  scenario,
  transcript,
  elapsed,
}: CoachingTipsProps) {
  const scenarioType = scenario.scenario_type?.toLowerCase() ?? "";
  const tips = SCENARIO_TIPS[scenarioType] ?? SCENARIO_TIPS["prospecting"]!;

  const liveTip = useMemo(
    () => getLiveCoachingTip(transcript, scenario, elapsed),
    [transcript, scenario, elapsed]
  );

  return (
    <div className="flex flex-col gap-4">
      {/* Approach section */}
      <div className="rounded-lg border bg-muted/30 p-3 space-y-2.5">
        <div className="flex items-center gap-1.5">
          <BookOpen className="h-3.5 w-3.5 text-muted-foreground" />
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Approach
          </p>
        </div>

        {/* Focus areas */}
        {scenario.focus_areas.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {scenario.focus_areas.map((area) => (
              <span
                key={area}
                className="inline-flex items-center rounded-md bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground"
              >
                {area}
              </span>
            ))}
          </div>
        )}

        {/* Success criteria */}
        <div className="rounded-md bg-background/60 px-2.5 py-2">
          <div className="flex items-start gap-1.5">
            <Target className="mt-0.5 h-3 w-3 shrink-0 text-muted-foreground/70" />
            <p className="text-[11px] leading-relaxed text-muted-foreground">
              {scenario.success_criteria}
            </p>
          </div>
        </div>

        {/* Scenario-specific tips */}
        <div className="space-y-1">
          {tips.map((tip, i) => (
            <div key={i} className="flex items-start gap-1.5">
              <span className="mt-px text-[10px] text-muted-foreground/50 tabular-nums">
                {i + 1}.
              </span>
              <p className="text-[11px] leading-relaxed text-muted-foreground/80">
                {tip}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* Live coaching section */}
      <div className="rounded-lg border p-3 space-y-2">
        <div className="flex items-center gap-1.5">
          <Lightbulb className="h-3.5 w-3.5 text-muted-foreground" />
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Live Coaching
          </p>
        </div>

        {liveTip ? (
          <div
            className={cn(
              "rounded-md px-2.5 py-2 transition-all duration-300 animate-in fade-in-0 slide-in-from-bottom-1",
              liveTip.type === "positive"
                ? "border border-emerald-500/20 bg-emerald-500/5"
                : "border border-primary/20 bg-primary/5"
            )}
          >
            <div className="flex items-start gap-1.5">
              {liveTip.type === "positive" ? (
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
              ) : (
                <Lightbulb className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
              )}
              <p
                className={cn(
                  "text-[11px] leading-relaxed",
                  liveTip.type === "positive"
                    ? "text-emerald-600 dark:text-emerald-400"
                    : "text-foreground/80"
                )}
              >
                {liveTip.text}
              </p>
            </div>
          </div>
        ) : (
          <p className="text-[11px] text-muted-foreground/50 italic">
            {transcript.length === 0
              ? "Tips will appear as you talk..."
              : "Listening..."}
          </p>
        )}
      </div>
    </div>
  );
}
