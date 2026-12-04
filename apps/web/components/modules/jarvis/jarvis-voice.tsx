"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ConversationProvider,
  useConversationControls,
  useConversationStatus,
  useConversationMode,
} from "@elevenlabs/react";
import { useQueryClient } from "@tanstack/react-query";
import { Mic, MicOff, Loader2, Volume2, CheckCircle2 } from "lucide-react";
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
  const queryClient = useQueryClient();
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Dual-path: track chat history for our API and action results
  const [chatHistory, setChatHistory] = useState<
    Array<{ role: string; content: string }>
  >([]);
  const [lastAction, setLastAction] = useState<{
    type: string;
    message: string;
  } | null>(null);
  const [actionProcessing, setActionProcessing] = useState(false);

  // Track how many user transcript entries we've already processed
  const processedCountRef = useRef(0);

  const isConnected = status === "connected";
  const isConnecting = status === "connecting";

  // Send user transcript to our chat API for action execution (background, non-blocking)
  const processTranscript = useCallback(
    async (userText: string) => {
      const messages = [...chatHistory, { role: "user", content: userText }];
      setChatHistory(messages);
      setActionProcessing(true);

      try {
        const res = await fetch("/api/jarvis/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ messages }),
        });

        if (res.ok) {
          const data = await res.json();
          setChatHistory((prev) => [
            ...prev,
            { role: "assistant", content: data.message },
          ]);

          if (data.action_result?.success) {
            setLastAction({
              type: data.action?.type ?? "action",
              message: data.action_result.message ?? data.message,
            });
            // Invalidate caches so dashboard data refreshes
            queryClient.invalidateQueries({ queryKey: ["deals"] });
            queryClient.invalidateQueries({ queryKey: ["tasks"] });
            queryClient.invalidateQueries({ queryKey: ["contacts"] });
            queryClient.invalidateQueries({ queryKey: ["activities"] });
          }
        }
      } catch (err) {
        console.error("Jarvis chat API error:", err);
      } finally {
        setActionProcessing(false);
      }
    },
    [chatHistory, queryClient]
  );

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

  // When a new user transcript entry appears, send it to our chat API
  useEffect(() => {
    const userEntries = transcript.filter((e) => e.role === "user");
    if (userEntries.length > processedCountRef.current) {
      const newEntry = userEntries[userEntries.length - 1];
      processedCountRef.current = userEntries.length;
      // Fire-and-forget — don't block the voice flow
      processTranscript(newEntry.text);
    }
  }, [transcript, processTranscript]);

  const handleToggle = useCallback(async () => {
    setError(null);
    if (isConnected) {
      await endSession();
    } else if (!isConnecting) {
      try {
        setTranscript([]);
        setChatHistory([]);
        setLastAction(null);
        processedCountRef.current = 0;
        // Fetch signed URL from our server (bypasses ElevenLabs LiveKit
        // infrastructure which is broken — goes direct to their WebSocket).
        const urlRes = await fetch("/api/voice/signed-url", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ agent_id: AGENT_ID }),
        });
        if (!urlRes.ok) {
          throw new Error("Could not authorize voice session");
        }
        const { signed_url } = (await urlRes.json()) as { signed_url: string };
        await startSession({ signedUrl: signed_url, connectionType: "websocket" });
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

        {/* Action processing indicator */}
        {actionProcessing && (
          <div className="mt-2 flex items-center gap-1.5 rounded-lg bg-muted/50 px-3 py-1.5">
            <Loader2 className="h-3 w-3 animate-spin text-muted-foreground" />
            <p className="text-[10px] text-muted-foreground">
              Executing action...
            </p>
          </div>
        )}

        {/* Action success confirmation */}
        {lastAction && !actionProcessing && (
          <div className="mt-2 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-center">
            <div className="flex items-center justify-center gap-1">
              <CheckCircle2 className="h-3 w-3 text-emerald-500" />
              <p className="text-xs font-medium text-emerald-500">
                {lastAction.type.replace(/_/g, " ").toLowerCase()}
              </p>
            </div>
            <p className="mt-0.5 text-[10px] text-muted-foreground">
              {lastAction.message}
            </p>
          </div>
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
