"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ConversationProvider,
  useConversationControls,
  useConversationStatus,
  useConversationMode,
} from "@elevenlabs/react";
import { useRouter } from "next/navigation";
import { useCreateSession } from "@/hooks/use-training";
import { Mic, MicOff, Loader2, Volume2, Square, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { CoachingTips } from "./coaching-tips";

const ROLEPLAY_AGENT_ID =
  process.env.NEXT_PUBLIC_ELEVENLABS_ROLEPLAY_AGENT_ID ??
  "agent_2501kpd0d6aaf6nrde3vwnyxj1xr";

const VOICE_MALE =
  process.env.NEXT_PUBLIC_ELEVENLABS_VOICE_MALE ?? "ljX1ZrXuDIIRVcmiVSyR";
const VOICE_FEMALE =
  process.env.NEXT_PUBLIC_ELEVENLABS_VOICE_FEMALE ?? "qSeXEcewz7tA0Q0qk9fH";

interface TranscriptEntry {
  role: "user" | "agent";
  text: string;
}

interface Scenario {
  id: string;
  title: string;
  description: string;
  scenario_type: string;
  difficulty: string;
  persona_name: string;
  persona_backstory: string;
  persona_instructions: string;
  persona_gender?: "male" | "female" | "neutral" | null;
  property_context: string | null;
  success_criteria: string;
  focus_areas: string[];
  estimated_minutes: number;
}

interface RoleplaySessionProps {
  scenario: Scenario;
}

function VoiceSession({ scenario }: RoleplaySessionProps) {
  const { startSession, endSession, sendContextualUpdate } =
    useConversationControls();
  const { status, message } = useConversationStatus();
  const { isSpeaking } = useConversationMode();
  const router = useRouter();
  const createSession = useCreateSession();

  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [started, setStarted] = useState(false);
  const [scoring, setScoring] = useState(false);

  // Timer
  const [elapsed, setElapsed] = useState(0);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startTimeRef = useRef<number>(0);

  // Track whether we've sent the contextual update after connection
  const contextSentRef = useRef(false);

  const isConnected = status === "connected";
  const isConnecting = status === "connecting";

  // Track transcript from ElevenLabs messages
  useEffect(() => {
    if (!message) return;
    const msg = message as { role?: string; message?: string };
    if (msg.role && msg.message) {
      setTranscript((prev) => [
        ...prev,
        { role: msg.role as "user" | "agent", text: msg.message as string },
      ]);
    }
  }, [message]);

  // Send roleplay context as a contextual update once connected
  useEffect(() => {
    if (isConnected && started && !contextSentRef.current) {
      contextSentRef.current = true;

      const roleplayContext = [
        `ROLE-PLAY MODE: You are playing the character "${scenario.persona_name}" in a real estate training scenario.`,
        `SCENARIO: ${scenario.title}`,
        `YOUR CHARACTER: ${scenario.persona_backstory}`,
        `HOW TO BEHAVE: ${scenario.persona_instructions}`,
        scenario.property_context
          ? `PROPERTY CONTEXT: ${scenario.property_context}`
          : "",
        `Stay in character the entire time. React naturally. Do NOT break character or mention that you are AI.`,
        `Start by greeting as ${scenario.persona_name}.`,
      ]
        .filter(Boolean)
        .join("\n\n");

      sendContextualUpdate(roleplayContext);
    }
  }, [isConnected, started, scenario, sendContextualUpdate]);

  // Timer effect
  useEffect(() => {
    if (isConnected && started) {
      if (!startTimeRef.current) startTimeRef.current = Date.now();
      intervalRef.current = setInterval(() => {
        setElapsed(Math.floor((Date.now() - startTimeRef.current) / 1000));
      }, 1000);
    }

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [isConnected, started]);

  const formatTime = (secs: number) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  const handleStart = useCallback(async () => {
    setError(null);
    try {
      // Create the session record first
      const session = await createSession.mutateAsync({
        scenario_id: scenario.id,
        scenario_title: scenario.title,
        scenario_type: scenario.scenario_type,
        difficulty: scenario.difficulty,
      });
      setSessionId(session.id);

      setTranscript([]);
      startTimeRef.current = Date.now();
      contextSentRef.current = false;
      setStarted(true);

      // Pick voice based on the character's gender (default to female for neutral/unset)
      const voiceId =
        scenario.persona_gender === "male" ? VOICE_MALE : VOICE_FEMALE;

      // Fetch signed URL from our server (bypasses ElevenLabs LiveKit
      // infrastructure which is broken — goes direct to their WebSocket).
      const urlRes = await fetch("/api/voice/signed-url", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agent_id: ROLEPLAY_AGENT_ID }),
      });
      if (!urlRes.ok) {
        throw new Error("Could not authorize voice session");
      }
      const { signed_url } = (await urlRes.json()) as { signed_url: string };

      // Connect using signedUrl (WebSocket direct to ElevenLabs Conv AI endpoint)
      // with the per-character voice override. The roleplay context is sent via
      // sendContextualUpdate after connection.
      await startSession({
        signedUrl: signed_url,
        connectionType: "websocket",
        overrides: {
          tts: {
            voiceId,
          },
        },
      });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start session"
      );
    }
  }, [scenario, startSession, createSession]);

  const handleEnd = useCallback(async () => {
    if (!sessionId) return;
    setScoring(true);

    try {
      // End the ElevenLabs session
      await endSession();
      if (intervalRef.current) clearInterval(intervalRef.current);

      // Build transcript text
      const transcriptText = transcript
        .map(
          (e) =>
            `${e.role === "user" ? "Agent" : scenario.persona_name}: ${e.text}`
        )
        .join("\n");

      // POST to scoring API
      const res = await fetch("/api/training/score", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          transcript: transcriptText,
          scenario_id: scenario.id,
          duration_seconds: elapsed,
        }),
      });

      if (!res.ok) throw new Error("Scoring failed");

      // Navigate to results
      router.push(`/training/results/${sessionId}`);
    } catch (err) {
      setScoring(false);
      setError(
        err instanceof Error ? err.message : "Failed to score session"
      );
    }
  }, [sessionId, endSession, transcript, scenario, elapsed, router]);

  // Pre-session: show scenario brief + start button
  if (!started) {
    return (
      <div className="space-y-6">
        <div className="rounded-lg border p-5 space-y-3">
          <h3 className="font-medium">Scenario Brief</h3>
          <p className="text-sm text-muted-foreground leading-relaxed">
            {scenario.description}
          </p>
          <div className="flex items-center gap-4 text-xs text-muted-foreground">
            <span>
              Practice with: <strong>{scenario.persona_name}</strong>
            </span>
            <span>~{scenario.estimated_minutes} min</span>
          </div>

          <div className="rounded-md bg-muted/50 p-3">
            <p className="text-xs font-medium text-muted-foreground mb-1">
              What to aim for:
            </p>
            <p className="text-xs text-muted-foreground">
              {scenario.success_criteria}
            </p>
          </div>
        </div>

        <div className="text-center">
          <Button size="lg" onClick={handleStart}>
            <Play className="mr-2 h-4 w-4" />
            Start Practice
          </Button>
        </div>

        {error && (
          <div className="rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2">
            <p className="text-xs text-destructive">{error}</p>
          </div>
        )}
      </div>
    );
  }

  // Scoring state
  if (scoring) {
    return (
      <div className="flex min-h-[300px] flex-col items-center justify-center gap-3">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm font-medium">Scoring your session...</p>
        <p className="text-xs text-muted-foreground">
          Analyzing your conversation with {scenario.persona_name}
        </p>
      </div>
    );
  }

  // Active session
  return (
    <div className="flex flex-col gap-4 lg:flex-row">
      {/* Main transcript area */}
      <div className="min-w-0 flex-1 space-y-4">
        {/* Session header */}
        <div className="flex items-center justify-between rounded-lg border p-3">
          <div className="flex items-center gap-3">
            {/* Status indicator */}
            <div
              className={cn(
                "flex h-10 w-10 items-center justify-center rounded-full transition-all",
                isConnecting
                  ? "bg-muted"
                  : isConnected && isSpeaking
                    ? "bg-primary/10 ring-2 ring-primary/20"
                    : isConnected
                      ? "bg-red-500/10 animate-pulse ring-2 ring-red-500/20"
                      : "bg-muted"
              )}
            >
              {isConnecting ? (
                <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
              ) : isConnected && isSpeaking ? (
                <Volume2 className="h-5 w-5 text-primary" />
              ) : isConnected ? (
                <Mic className="h-5 w-5 text-red-500" />
              ) : (
                <MicOff className="h-5 w-5 text-muted-foreground" />
              )}
            </div>
            <div>
              <p className="text-sm font-medium">
                {isConnecting
                  ? "Connecting..."
                  : isConnected && isSpeaking
                    ? `${scenario.persona_name} speaking...`
                    : isConnected
                      ? "Listening..."
                      : "Disconnected"}
              </p>
              <p className="text-xs text-muted-foreground tabular-nums">
                {formatTime(elapsed)}
              </p>
            </div>
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleEnd}
            disabled={!isConnected || transcript.length === 0}
            className="text-destructive hover:text-destructive"
          >
            <Square className="mr-1.5 h-3.5 w-3.5 fill-current" />
            End Session
          </Button>
        </div>

        {/* Live transcript */}
        <div className="rounded-lg border">
          <div className="max-h-96 overflow-y-auto p-4">
            {transcript.length === 0 ? (
              <p className="text-center text-xs text-muted-foreground">
                Conversation will appear here...
              </p>
            ) : (
              <div className="space-y-3">
                {transcript.map((entry, i) => (
                  <div key={i} className="text-sm leading-relaxed">
                    <span
                      className={cn(
                        "font-medium",
                        entry.role === "agent"
                          ? "text-primary"
                          : "text-muted-foreground"
                      )}
                    >
                      {entry.role === "agent" ? scenario.persona_name : "You"}:
                    </span>{" "}
                    <span className="text-foreground/80">{entry.text}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Error */}
        {error && (
          <div className="rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2">
            <p className="text-xs text-destructive">{error}</p>
          </div>
        )}
      </div>

      {/* Coaching panel — right on desktop, below on mobile */}
      <div className="w-full shrink-0 lg:w-64">
        <CoachingTips
          scenario={scenario}
          transcript={transcript}
          elapsed={elapsed}
        />
      </div>
    </div>
  );
}

export function RoleplaySession({ scenario }: RoleplaySessionProps) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="flex min-h-[200px] flex-col items-center justify-center gap-3">
        <Mic className="h-8 w-8 text-muted-foreground/30" />
        <p className="text-xs text-muted-foreground/50">
          Loading voice session...
        </p>
      </div>
    );
  }

  return (
    <ConversationProvider>
      <VoiceSession scenario={scenario} />
    </ConversationProvider>
  );
}
