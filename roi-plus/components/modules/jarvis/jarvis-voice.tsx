"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ConversationProvider,
  useConversationControls,
  useConversationStatus,
  useConversationMode,
} from "@elevenlabs/react";
import { Mic, MicOff, Loader2, Volume2 } from "lucide-react";
import { cn } from "@/lib/utils";

const AGENT_ID = process.env.NEXT_PUBLIC_ELEVENLABS_AGENT_ID ?? "agent_4101kpbp0pykey1re33v0qrfdq2x";

interface TranscriptEntry {
  role: "user" | "agent";
  text: string;
}

function VoiceInterface() {
  const { startSession, endSession } = useConversationControls();
  const { status, message } = useConversationStatus();
  const { isSpeaking } = useConversationMode();
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  const isConnected = status === "connected";
  const isConnecting = status === "connecting";

  // Track transcript from messages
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

  const handleToggle = useCallback(async () => {
    setError(null);
    if (isConnected) {
      await endSession();
    } else if (!isConnecting) {
      try {
        setTranscript([]);
        await startSession({ agentId: AGENT_ID });
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Failed to start voice session"
        );
      }
    }
  }, [isConnected, isConnecting, startSession, endSession]);

  // Derive display state
  let stateLabel = "Tap to talk";
  let stateColor = "text-orange-500";
  let ringClass = "";
  let IconComponent = Mic;

  if (isConnecting) {
    stateLabel = "Connecting...";
    stateColor = "text-muted-foreground";
    IconComponent = Loader2;
  } else if (isConnected && isSpeaking) {
    stateLabel = "Jarvis speaking...";
    stateColor = "text-primary";
    IconComponent = Volume2;
    ringClass = "ring-2 ring-primary/30 ring-offset-2 ring-offset-card";
  } else if (isConnected) {
    stateLabel = "Listening...";
    stateColor = "text-red-500";
    ringClass = "animate-pulse ring-2 ring-red-500/30 ring-offset-2 ring-offset-card";
  }

  return (
    <div className="flex h-full flex-col items-center">
      {/* Mic button */}
      <div className="flex flex-1 flex-col items-center justify-center gap-4">
        <button
          onClick={handleToggle}
          disabled={isConnecting}
          className={cn(
            "flex h-20 w-20 items-center justify-center rounded-full transition-all duration-200",
            isConnected
              ? "bg-red-500/10 hover:bg-red-500/20"
              : "bg-orange-500/10 hover:bg-orange-500/20",
            ringClass,
            isConnecting && "cursor-wait opacity-60"
          )}
          aria-label={isConnected ? "End conversation" : "Start conversation"}
        >
          {isConnecting ? (
            <Loader2 className="h-8 w-8 animate-spin text-muted-foreground" />
          ) : isConnected ? (
            <IconComponent
              className={cn(
                "h-8 w-8",
                isSpeaking ? "text-primary" : "text-red-500"
              )}
            />
          ) : (
            <Mic className="h-8 w-8 text-orange-500" />
          )}
        </button>

        <p className={cn("text-xs font-medium", stateColor)}>{stateLabel}</p>

        {isConnected && (
          <p className="text-[10px] text-muted-foreground/50">
            Tap again to end
          </p>
        )}
      </div>

      {/* Error display */}
      {error && (
        <div className="mx-3 mb-3 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2">
          <p className="text-xs text-destructive">{error}</p>
        </div>
      )}

      {/* Transcript */}
      {transcript.length > 0 && (
        <div className="w-full border-t">
          <div className="max-h-48 overflow-y-auto p-3">
            <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Transcript
            </p>
            <div className="space-y-2">
              {transcript.map((entry, i) => (
                <div key={i} className="text-xs leading-relaxed">
                  <span
                    className={cn(
                      "font-medium",
                      entry.role === "agent"
                        ? "text-primary"
                        : "text-muted-foreground"
                    )}
                  >
                    {entry.role === "agent" ? "Jarvis" : "You"}:
                  </span>{" "}
                  <span className="text-foreground/80">{entry.text}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export function JarvisVoice() {
  const [mounted, setMounted] = useState(false);

  // Only render client-side to avoid SSR issues with WebSocket/audio APIs
  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3">
        <Mic className="h-8 w-8 text-muted-foreground/30" />
        <p className="text-xs text-muted-foreground/50">Loading voice...</p>
      </div>
    );
  }

  return (
    <ConversationProvider>
      <VoiceInterface />
    </ConversationProvider>
  );
}
