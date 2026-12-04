# ROI+ Jarvis Voice Interface — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Jarvis a voice-to-action assistant. Agent presses a mic button, speaks naturally ("Create a new deal for John Doe at 6724 Cabana Del Sol for 390k"), Jarvis understands the intent, asks follow-up questions if needed, executes the action, and confirms via ElevenLabs voice.

**Architecture:** Browser Web Speech API for speech-to-text (free, real-time). Claude API for conversational intent parsing and multi-turn dialogue. ElevenLabs API for text-to-speech responses. Existing Supabase mutations for action execution. Push-to-talk activation.

**Tech Stack:** Web Speech API (browser-native), @anthropic-ai/sdk (Claude), ElevenLabs REST API, existing Next.js 16 + Supabase stack.

---

## File Structure (Jarvis Voice additions)

```
roi-plus/
├── app/
│   └── api/
│       └── jarvis/
│           ├── chat/route.ts              # POST — conversational Claude endpoint
│           └── speak/route.ts             # POST — ElevenLabs TTS endpoint
├── components/
│   ├── layout/
│   │   └── jarvis-sidebar.tsx             # Modified — add voice mode UI
│   └── modules/
│       └── jarvis/
│           ├── voice-button.tsx           # Push-to-talk mic button
│           ├── voice-transcript.tsx        # Real-time speech transcript display
│           ├── conversation-thread.tsx     # Chat-style conversation history
│           └── conversation-message.tsx    # Single message bubble (user or Jarvis)
├── lib/
│   └── jarvis/
│       ├── voice-prompts.ts              # System prompts for conversational Jarvis
│       ├── action-executor.ts            # Maps parsed intents to real mutations
│       ├── elevenlabs.ts                 # ElevenLabs TTS client
│       └── conversation.ts              # Conversation state management
└── hooks/
    ├── use-speech-recognition.ts         # Web Speech API hook
    ├── use-jarvis-conversation.ts        # Multi-turn conversation state + API calls
    └── use-text-to-speech.ts             # ElevenLabs playback hook
```

---

### Task 1: Speech Recognition Hook

**Files:**
- Create: `roi-plus/hooks/use-speech-recognition.ts`

- [ ] **Step 1: Create the Web Speech API hook**

Create `roi-plus/hooks/use-speech-recognition.ts`:

```typescript
"use client";

import { useState, useRef, useCallback, useEffect } from "react";

interface UseSpeechRecognitionReturn {
  isListening: boolean;
  transcript: string;
  interimTranscript: string;
  startListening: () => void;
  stopListening: () => void;
  isSupported: boolean;
  error: string | null;
}

export function useSpeechRecognition(): UseSpeechRecognitionReturn {
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState("");
  const [interimTranscript, setInterimTranscript] = useState("");
  const [error, setError] = useState<string | null>(null);
  const recognitionRef = useRef<SpeechRecognition | null>(null);

  const isSupported = typeof window !== "undefined" && ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);

  const startListening = useCallback(() => {
    if (!isSupported) {
      setError("Speech recognition not supported in this browser");
      return;
    }

    setError(null);
    setTranscript("");
    setInterimTranscript("");

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();

    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";

    recognition.onstart = () => setIsListening(true);

    recognition.onresult = (event: SpeechRecognitionEvent) => {
      let final = "";
      let interim = "";

      for (let i = 0; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) {
          final += result[0].transcript;
        } else {
          interim += result[0].transcript;
        }
      }

      setTranscript(final);
      setInterimTranscript(interim);
    };

    recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
      if (event.error !== "aborted") {
        setError(`Speech recognition error: ${event.error}`);
      }
      setIsListening(false);
    };

    recognition.onend = () => setIsListening(false);

    recognitionRef.current = recognition;
    recognition.start();
  }, [isSupported]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
    setIsListening(false);
  }, []);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
    };
  }, []);

  return {
    isListening,
    transcript,
    interimTranscript,
    startListening,
    stopListening,
    isSupported,
    error,
  };
}
```

You may need to add Web Speech API type declarations. Create `roi-plus/types/speech.d.ts`:

```typescript
interface SpeechRecognition extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start(): void;
  stop(): void;
  abort(): void;
  onstart: ((this: SpeechRecognition, ev: Event) => void) | null;
  onresult: ((this: SpeechRecognition, ev: SpeechRecognitionEvent) => void) | null;
  onerror: ((this: SpeechRecognition, ev: SpeechRecognitionErrorEvent) => void) | null;
  onend: ((this: SpeechRecognition, ev: Event) => void) | null;
}

interface SpeechRecognitionEvent extends Event {
  results: SpeechRecognitionResultList;
}

interface SpeechRecognitionResultList {
  length: number;
  [index: number]: SpeechRecognitionResult;
}

interface SpeechRecognitionResult {
  isFinal: boolean;
  length: number;
  [index: number]: SpeechRecognitionAlternative;
}

interface SpeechRecognitionAlternative {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
  message: string;
}

declare var SpeechRecognition: {
  new (): SpeechRecognition;
};

interface Window {
  SpeechRecognition: typeof SpeechRecognition;
  webkitSpeechRecognition: typeof SpeechRecognition;
}
```

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/hooks/use-speech-recognition.ts roi-plus/types/speech.d.ts
git commit -m "feat: add Web Speech API hook for push-to-talk voice input"
```

---

### Task 2: ElevenLabs TTS + Voice Prompts

**Files:**
- Create: `roi-plus/lib/jarvis/elevenlabs.ts`
- Create: `roi-plus/lib/jarvis/voice-prompts.ts`
- Create: `roi-plus/app/api/jarvis/speak/route.ts`
- Create: `roi-plus/hooks/use-text-to-speech.ts`

- [ ] **Step 1: Create the ElevenLabs client**

Create `roi-plus/lib/jarvis/elevenlabs.ts`:

```typescript
const ELEVENLABS_API_URL = "https://api.elevenlabs.io/v1";

// Default to "Rachel" voice — a clear, professional female voice
// Can be changed to any ElevenLabs voice ID
const DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM";

export async function textToSpeech(
  text: string,
  options?: { voiceId?: string }
): Promise<ArrayBuffer> {
  const apiKey = process.env.ELEVENLABS_API_KEY;
  if (!apiKey) {
    throw new Error("ELEVENLABS_API_KEY is not configured");
  }

  const voiceId = options?.voiceId ?? DEFAULT_VOICE_ID;

  const response = await fetch(
    `${ELEVENLABS_API_URL}/text-to-speech/${voiceId}`,
    {
      method: "POST",
      headers: {
        "xi-api-key": apiKey,
        "Content-Type": "application/json",
        Accept: "audio/mpeg",
      },
      body: JSON.stringify({
        text,
        model_id: "eleven_turbo_v2_5",
        voice_settings: {
          stability: 0.5,
          similarity_boost: 0.75,
          style: 0.3,
          use_speaker_boost: true,
        },
      }),
    }
  );

  if (!response.ok) {
    const error = await response.text();
    throw new Error(`ElevenLabs API error: ${response.status} — ${error}`);
  }

  return response.arrayBuffer();
}
```

- [ ] **Step 2: Create voice-specific prompts**

Create `roi-plus/lib/jarvis/voice-prompts.ts`:

```typescript
export const JARVIS_CONVERSATION_SYSTEM_PROMPT = `You are Jarvis, a voice-activated AI assistant for real estate agents using the ROI+ platform. You help agents manage their business through natural conversation.

You can perform these ACTIONS:
1. CREATE_DEAL — Create a new real estate deal/transaction
2. ADD_MILESTONE — Add a custom milestone to an existing deal
3. ADD_STAKEHOLDER — Add a party to a deal (lender, title company, etc.)
4. ADD_NOTE — Add a note to a deal's activity feed
5. UPDATE_DEAL — Update deal details (price, dates, status)
6. SEARCH_DEALS — Look up deals by address or client name
7. GET_STATUS — Get the status/summary of a specific deal
8. GENERAL — Answer general real estate questions or chat

CONVERSATION RULES:
- You are speaking out loud to the agent — keep responses SHORT and conversational (1-3 sentences max)
- If the agent gives you enough info to act, DO IT and confirm
- If info is missing, ask ONE follow-up question at a time (don't ask for everything at once)
- Use the agent's language style — casual, professional, efficient
- When confirming actions, read back the key details so the agent can verify
- NEVER say you can't do something — if it's outside your capabilities, suggest an alternative

RESPONSE FORMAT:
Return JSON with these fields:
{
  "message": "What Jarvis says back to the agent (spoken aloud via TTS)",
  "action": null or {
    "type": "CREATE_DEAL" | "ADD_MILESTONE" | "ADD_STAKEHOLDER" | "ADD_NOTE" | "UPDATE_DEAL" | "SEARCH_DEALS" | "GET_STATUS" | "GENERAL",
    "data": { ... structured data for the action },
    "complete": true/false (false if still gathering info)
  },
  "follow_up_needed": true/false
}

For CREATE_DEAL, the data object should have:
{
  "client_first_name": "string",
  "client_last_name": "string or null",
  "property_address": "string",
  "city": "string or null",
  "state": "string or null",
  "zip": "string or null",
  "type": "buyer" | "seller" | "dual",
  "contract_price": number or null,
  "projected_close_date": "YYYY-MM-DD or null",
  "contract_date": "YYYY-MM-DD or null"
}

For ADD_NOTE, the data object should have:
{
  "deal_id": "uuid or null (if unknown, describe the deal)",
  "deal_search": "search term if deal_id unknown",
  "content": "the note text"
}

For ADD_STAKEHOLDER, the data object should have:
{
  "deal_id": "uuid or null",
  "deal_search": "search term if deal_id unknown",
  "role": "lender" | "title" | "inspector" | "appraiser" | "attorney" | "other",
  "name": "string",
  "company": "string or null",
  "phone": "string or null",
  "email": "string or null"
}

When the agent mentions dates relatively ("45 days from now", "end of next month"), calculate the actual date from today's date which is: ${new Date().toISOString().split("T")[0]}.

Return ONLY valid JSON — no markdown, no explanation.`;
```

- [ ] **Step 3: Create the TTS API route**

Create `roi-plus/app/api/jarvis/speak/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { textToSpeech } from "@/lib/jarvis/elevenlabs";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();

  if (!user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { text, voice_id } = await request.json();

  if (!text) {
    return NextResponse.json({ error: "text is required" }, { status: 400 });
  }

  try {
    const audioBuffer = await textToSpeech(text, { voiceId: voice_id });

    return new NextResponse(audioBuffer, {
      headers: {
        "Content-Type": "audio/mpeg",
        "Content-Length": audioBuffer.byteLength.toString(),
      },
    });
  } catch (error) {
    console.error("TTS error:", error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "TTS failed" },
      { status: 500 }
    );
  }
}
```

- [ ] **Step 4: Create the TTS playback hook**

Create `roi-plus/hooks/use-text-to-speech.ts`:

```typescript
"use client";

import { useState, useRef, useCallback } from "react";

interface UseTextToSpeechReturn {
  speak: (text: string) => Promise<void>;
  stop: () => void;
  isSpeaking: boolean;
  error: string | null;
}

export function useTextToSpeech(): UseTextToSpeechReturn {
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const speak = useCallback(async (text: string) => {
    setError(null);

    try {
      // Stop any current playback
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }

      setIsSpeaking(true);

      const response = await fetch("/api/jarvis/speak", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      if (!response.ok) {
        const body = await response.json().catch(() => ({ error: "TTS request failed" }));
        throw new Error(body.error ?? "TTS request failed");
      }

      const audioBlob = await response.blob();
      const audioUrl = URL.createObjectURL(audioBlob);

      const audio = new Audio(audioUrl);
      audioRef.current = audio;

      audio.onended = () => {
        setIsSpeaking(false);
        URL.revokeObjectURL(audioUrl);
        audioRef.current = null;
      };

      audio.onerror = () => {
        setIsSpeaking(false);
        setError("Audio playback failed");
        URL.revokeObjectURL(audioUrl);
        audioRef.current = null;
      };

      await audio.play();
    } catch (err) {
      setIsSpeaking(false);
      setError(err instanceof Error ? err.message : "TTS failed");
    }
  }, []);

  const stop = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setIsSpeaking(false);
  }, []);

  return { speak, stop, isSpeaking, error };
}
```

- [ ] **Step 5: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 6: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/elevenlabs.ts roi-plus/lib/jarvis/voice-prompts.ts roi-plus/app/api/jarvis/speak/ roi-plus/hooks/use-text-to-speech.ts
git commit -m "feat: add ElevenLabs TTS client, voice prompts, speak API, and playback hook"
```

---

### Task 3: Conversational AI Chat Endpoint + Action Executor

**Files:**
- Create: `roi-plus/lib/jarvis/action-executor.ts`
- Create: `roi-plus/lib/jarvis/conversation.ts`
- Create: `roi-plus/app/api/jarvis/chat/route.ts`

- [ ] **Step 1: Create the action executor**

Create `roi-plus/lib/jarvis/action-executor.ts`:

```typescript
import { createClient } from "@/lib/supabase/client";
import { createDeal } from "@/lib/deals/actions";
import { createStakeholder } from "@/lib/deals/actions";
import { addActivityNote } from "@/lib/deals/actions";
import type { CreateDealInput } from "@/lib/deals/schemas";

interface ActionResult {
  success: boolean;
  message: string;
  data?: Record<string, unknown>;
}

export async function executeAction(
  actionType: string,
  actionData: Record<string, unknown>,
  userId: string,
  organizationId: string
): Promise<ActionResult> {
  try {
    switch (actionType) {
      case "CREATE_DEAL":
        return await handleCreateDeal(actionData, userId, organizationId);

      case "ADD_NOTE":
        return await handleAddNote(actionData, userId, organizationId);

      case "ADD_STAKEHOLDER":
        return await handleAddStakeholder(actionData);

      case "SEARCH_DEALS":
        return await handleSearchDeals(actionData, organizationId);

      case "GET_STATUS":
        return await handleGetStatus(actionData, organizationId);

      default:
        return { success: true, message: "Acknowledged" };
    }
  } catch (error) {
    return {
      success: false,
      message: error instanceof Error ? error.message : "Action failed",
    };
  }
}

async function handleCreateDeal(
  data: Record<string, unknown>,
  userId: string,
  organizationId: string
): Promise<ActionResult> {
  const input: CreateDealInput = {
    type: (data.type as "buyer" | "seller" | "dual") ?? "buyer",
    property_address: data.property_address as string,
    city: (data.city as string) ?? undefined,
    state: (data.state as string) ?? undefined,
    zip: (data.zip as string) ?? undefined,
    contract_price: data.contract_price as number ?? undefined,
    projected_close_date: (data.projected_close_date as string) ?? undefined,
    contract_date: (data.contract_date as string) ?? undefined,
    client_first_name: data.client_first_name as string,
    client_last_name: (data.client_last_name as string) ?? undefined,
  };

  const deal = await createDeal(input, userId, organizationId);

  return {
    success: true,
    message: `Deal created for ${input.client_first_name} at ${input.property_address}`,
    data: { deal_id: deal.id, portal_slug: deal.client_portal_slug },
  };
}

async function handleAddNote(
  data: Record<string, unknown>,
  userId: string,
  organizationId: string
): Promise<ActionResult> {
  const dealId = data.deal_id as string;
  const content = data.content as string;

  if (!dealId || !content) {
    return { success: false, message: "Need deal_id and content for a note" };
  }

  await addActivityNote(organizationId, "deal", dealId, content, userId);

  return { success: true, message: "Note added to deal" };
}

async function handleAddStakeholder(
  data: Record<string, unknown>
): Promise<ActionResult> {
  const dealId = data.deal_id as string;
  if (!dealId) {
    return { success: false, message: "Need deal_id to add stakeholder" };
  }

  await createStakeholder(dealId, {
    role: (data.role as any) ?? "other",
    name: data.name as string,
    company: (data.company as string) ?? undefined,
    phone: (data.phone as string) ?? undefined,
    email: (data.email as string) ?? undefined,
  });

  return { success: true, message: `Added ${data.name} as ${data.role}` };
}

async function handleSearchDeals(
  data: Record<string, unknown>,
  organizationId: string
): Promise<ActionResult> {
  const supabase = createClient();
  const searchTerm = (data.query as string) ?? "";

  const { data: deals } = await supabase
    .from("deals")
    .select("id, property_address, status, health_score")
    .eq("organization_id", organizationId)
    .or(`property_address.ilike.%${searchTerm}%`)
    .limit(5);

  return {
    success: true,
    message: `Found ${deals?.length ?? 0} deals`,
    data: { deals: deals ?? [] },
  };
}

async function handleGetStatus(
  data: Record<string, unknown>,
  organizationId: string
): Promise<ActionResult> {
  const supabase = createClient();
  const dealId = data.deal_id as string;

  if (!dealId) {
    return { success: false, message: "Need a deal_id" };
  }

  const { data: deal } = await supabase
    .from("deals")
    .select("property_address, status, health_score, projected_close_date")
    .eq("id", dealId)
    .single();

  if (!deal) {
    return { success: false, message: "Deal not found" };
  }

  return {
    success: true,
    message: `${deal.property_address}: ${deal.status}, health ${deal.health_score}, closing ${deal.projected_close_date ?? "TBD"}`,
    data: { deal },
  };
}
```

- [ ] **Step 2: Create conversation state types**

Create `roi-plus/lib/jarvis/conversation.ts`:

```typescript
export interface ConversationMessage {
  role: "user" | "assistant";
  content: string;
  timestamp: number;
  action?: {
    type: string;
    executed: boolean;
    result?: string;
  };
}

export interface ConversationState {
  messages: ConversationMessage[];
  isProcessing: boolean;
}

export function formatConversationForClaude(messages: ConversationMessage[]): Array<{ role: "user" | "assistant"; content: string }> {
  return messages.map((msg) => ({
    role: msg.role,
    content: msg.role === "assistant"
      ? msg.content
      : msg.content,
  }));
}
```

- [ ] **Step 3: Create the chat API route**

Create `roi-plus/app/api/jarvis/chat/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";
import { getAnthropicClient } from "@/lib/jarvis/client";
import { JARVIS_CONVERSATION_SYSTEM_PROMPT } from "@/lib/jarvis/voice-prompts";
import { executeAction } from "@/lib/jarvis/action-executor";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();

  const { data: { user }, error: authError } = await supabase.auth.getUser();
  if (authError || !user) {
    return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  }

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const { messages } = await request.json();

  if (!messages || !Array.isArray(messages)) {
    return NextResponse.json({ error: "messages array required" }, { status: 400 });
  }

  try {
    const anthropic = getAnthropicClient();

    const response = await anthropic.messages.create({
      model: "claude-sonnet-4-20250514",
      max_tokens: 1024,
      system: JARVIS_CONVERSATION_SYSTEM_PROMPT,
      messages: messages.map((m: { role: string; content: string }) => ({
        role: m.role as "user" | "assistant",
        content: m.content,
      })),
    });

    const textBlock = response.content.find((b) => b.type === "text");
    if (!textBlock || textBlock.type !== "text") {
      throw new Error("No response from Claude");
    }

    // Parse the JSON response
    let jsonStr = textBlock.text.trim();
    const jsonMatch = jsonStr.match(/```(?:json)?\s*([\s\S]*?)```/);
    if (jsonMatch) jsonStr = jsonMatch[1].trim();

    const parsed = JSON.parse(jsonStr);

    // Execute action if present and complete
    let actionResult = null;
    if (parsed.action && parsed.action.complete && parsed.action.type !== "GENERAL") {
      actionResult = await executeAction(
        parsed.action.type,
        parsed.action.data,
        user.id,
        profile.organization_id
      );
    }

    return NextResponse.json({
      message: parsed.message,
      action: parsed.action ?? null,
      action_result: actionResult,
      follow_up_needed: parsed.follow_up_needed ?? false,
    });
  } catch (error) {
    console.error("Jarvis chat error:", error);
    return NextResponse.json(
      { error: error instanceof Error ? error.message : "Chat failed" },
      { status: 500 }
    );
  }
}
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/lib/jarvis/action-executor.ts roi-plus/lib/jarvis/conversation.ts roi-plus/app/api/jarvis/chat/
git commit -m "feat: add Jarvis conversational chat endpoint with action execution"
```

---

### Task 4: Conversation Hook

**Files:**
- Create: `roi-plus/hooks/use-jarvis-conversation.ts`

- [ ] **Step 1: Create the conversation hook**

Create `roi-plus/hooks/use-jarvis-conversation.ts`:

```typescript
"use client";

import { useState, useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { ConversationMessage } from "@/lib/jarvis/conversation";

interface JarvisResponse {
  message: string;
  action: { type: string; data: Record<string, unknown>; complete: boolean } | null;
  action_result: { success: boolean; message: string; data?: Record<string, unknown> } | null;
  follow_up_needed: boolean;
}

export function useJarvisConversation() {
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const queryClient = useQueryClient();

  const sendMessage = useCallback(async (userText: string): Promise<string> => {
    // Add user message
    const userMsg: ConversationMessage = {
      role: "user",
      content: userText,
      timestamp: Date.now(),
    };

    const updatedMessages = [...messages, userMsg];
    setMessages(updatedMessages);
    setIsProcessing(true);

    try {
      // Send to chat API with full conversation history
      const response = await fetch("/api/jarvis/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: updatedMessages.map((m) => ({
            role: m.role,
            content: m.content,
          })),
        }),
      });

      if (!response.ok) {
        const body = await response.json().catch(() => ({ error: "Request failed" }));
        throw new Error(body.error ?? "Chat request failed");
      }

      const data: JarvisResponse = await response.json();

      // Add assistant message
      const assistantMsg: ConversationMessage = {
        role: "assistant",
        content: data.message,
        timestamp: Date.now(),
        action: data.action
          ? {
              type: data.action.type,
              executed: data.action_result?.success ?? false,
              result: data.action_result?.message,
            }
          : undefined,
      };

      setMessages((prev) => [...prev, assistantMsg]);

      // Invalidate relevant queries if an action was executed
      if (data.action_result?.success) {
        queryClient.invalidateQueries({ queryKey: ["deals"] });
        queryClient.invalidateQueries({ queryKey: ["jarvis-insights"] });
      }

      return data.message;
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : "Something went wrong";
      const errorResponse: ConversationMessage = {
        role: "assistant",
        content: `Sorry, I ran into an issue: ${errorMsg}`,
        timestamp: Date.now(),
      };
      setMessages((prev) => [...prev, errorResponse]);
      return errorResponse.content;
    } finally {
      setIsProcessing(false);
    }
  }, [messages, queryClient]);

  const clearConversation = useCallback(() => {
    setMessages([]);
  }, []);

  return {
    messages,
    isProcessing,
    sendMessage,
    clearConversation,
  };
}
```

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/hooks/use-jarvis-conversation.ts
git commit -m "feat: add multi-turn Jarvis conversation hook with action execution"
```

---

### Task 5: Voice UI Components

**Files:**
- Create: `roi-plus/components/modules/jarvis/voice-button.tsx`
- Create: `roi-plus/components/modules/jarvis/conversation-message.tsx`
- Create: `roi-plus/components/modules/jarvis/conversation-thread.tsx`

- [ ] **Step 1: Create the push-to-talk button**

Create `roi-plus/components/modules/jarvis/voice-button.tsx`:

```typescript
"use client";

import { Mic, MicOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface VoiceButtonProps {
  isListening: boolean;
  isProcessing: boolean;
  isSpeaking: boolean;
  onToggle: () => void;
  disabled?: boolean;
}

export function VoiceButton({ isListening, isProcessing, isSpeaking, onToggle, disabled }: VoiceButtonProps) {
  const isActive = isListening || isProcessing || isSpeaking;

  return (
    <Button
      onClick={onToggle}
      disabled={disabled || isProcessing || isSpeaking}
      className={cn(
        "h-12 w-12 rounded-full transition-all",
        isListening
          ? "bg-destructive text-destructive-foreground hover:bg-destructive/90 animate-pulse"
          : isProcessing
            ? "bg-primary/50 text-primary-foreground"
            : "bg-primary text-primary-foreground hover:bg-primary/90"
      )}
    >
      {isProcessing ? (
        <Loader2 className="h-5 w-5 animate-spin" />
      ) : isListening ? (
        <MicOff className="h-5 w-5" />
      ) : (
        <Mic className="h-5 w-5" />
      )}
    </Button>
  );
}
```

- [ ] **Step 2: Create the conversation message bubble**

Create `roi-plus/components/modules/jarvis/conversation-message.tsx`:

```typescript
import { Sparkles, User, CheckCircle, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ConversationMessage } from "@/lib/jarvis/conversation";

interface ConversationMessageProps {
  message: ConversationMessage;
}

export function ConversationMessageBubble({ message }: ConversationMessageProps) {
  const isUser = message.role === "user";

  return (
    <div className={cn("flex gap-2", isUser ? "flex-row-reverse" : "flex-row")}>
      <div className={cn(
        "flex h-6 w-6 shrink-0 items-center justify-center rounded-full",
        isUser ? "bg-muted" : "bg-primary"
      )}>
        {isUser ? (
          <User className="h-3 w-3 text-muted-foreground" />
        ) : (
          <Sparkles className="h-3 w-3 text-primary-foreground" />
        )}
      </div>
      <div className={cn(
        "max-w-[85%] rounded-lg px-3 py-2",
        isUser ? "bg-primary text-primary-foreground" : "bg-muted"
      )}>
        <p className="text-sm leading-relaxed">{message.content}</p>
        {message.action && (
          <div className={cn(
            "mt-1.5 flex items-center gap-1 text-xs",
            message.action.executed ? "text-success" : "text-destructive"
          )}>
            {message.action.executed ? (
              <CheckCircle className="h-3 w-3" />
            ) : (
              <XCircle className="h-3 w-3" />
            )}
            <span>{message.action.result ?? message.action.type}</span>
          </div>
        )}
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Create the conversation thread**

Create `roi-plus/components/modules/jarvis/conversation-thread.tsx`:

```typescript
"use client";

import { useRef, useEffect } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ConversationMessageBubble } from "@/components/modules/jarvis/conversation-message";
import type { ConversationMessage } from "@/lib/jarvis/conversation";

interface ConversationThreadProps {
  messages: ConversationMessage[];
  interimTranscript?: string;
}

export function ConversationThread({ messages, interimTranscript }: ConversationThreadProps) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, interimTranscript]);

  if (messages.length === 0 && !interimTranscript) {
    return (
      <div className="flex flex-1 items-center justify-center text-center px-4">
        <div>
          <p className="text-sm text-muted-foreground">Tap the mic and start talking.</p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            "Create a deal for John Doe at 123 Main St..."
          </p>
        </div>
      </div>
    );
  }

  return (
    <ScrollArea className="flex-1 px-3">
      <div className="space-y-3 py-3">
        {messages.map((msg, i) => (
          <ConversationMessageBubble key={i} message={msg} />
        ))}
        {interimTranscript && (
          <div className="flex gap-2 flex-row-reverse">
            <div className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-muted">
              <span className="text-[10px] text-muted-foreground">...</span>
            </div>
            <div className="max-w-[85%] rounded-lg bg-primary/10 px-3 py-2">
              <p className="text-sm text-primary italic">{interimTranscript}</p>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </ScrollArea>
  );
}
```

- [ ] **Step 4: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 5: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/modules/jarvis/voice-button.tsx roi-plus/components/modules/jarvis/conversation-message.tsx roi-plus/components/modules/jarvis/conversation-thread.tsx
git commit -m "feat: add voice UI components — mic button, message bubbles, conversation thread"
```

---

### Task 6: Integrate Voice into Jarvis Sidebar

**Files:**
- Modify: `roi-plus/components/layout/jarvis-sidebar.tsx` — add voice mode toggle, mic button, conversation view

- [ ] **Step 1: Read and modify the Jarvis sidebar**

Read `roi-plus/components/layout/jarvis-sidebar.tsx`. Add a tab/toggle between "Insights" mode (current) and "Voice" mode (new). The voice mode shows:
- ConversationThread at the top (scrollable)
- VoiceButton (centered, large, prominent)
- Real-time interim transcript display
- Processing indicator when Claude is thinking
- Audio playback indicator when Jarvis is speaking

The sidebar should have a toggle at the top: [Insights | Voice]

In Voice mode:
- Uses `useSpeechRecognition()` for voice input
- Uses `useJarvisConversation()` for the multi-turn chat
- Uses `useTextToSpeech()` for playing Jarvis responses
- When agent taps mic → starts listening → stops on second tap → sends transcript to chat → plays response

Flow:
1. Agent taps mic → `startListening()` — mic turns red, shows real-time transcript
2. Agent taps mic again → `stopListening()` — captures final transcript
3. Auto-sends transcript to `sendMessage()` — shows processing spinner
4. Response comes back → `speak(response.message)` — plays audio
5. Conversation thread shows the exchange

- [ ] **Step 2: Verify build**

```bash
cd roi-plus && npm run build
```

- [ ] **Step 3: Commit**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones
git add roi-plus/components/layout/jarvis-sidebar.tsx
git commit -m "feat: integrate voice mode into Jarvis sidebar with push-to-talk and conversation"
```

---

### Task 7: Push + Deploy + Test

- [ ] **Step 1: Push**

```bash
cd C:/Users/Chato/ROI+/.claude/worktrees/cool-jones && git push
```

- [ ] **Step 2: Add ELEVENLABS_API_KEY to Vercel environment variables**

User needs to add `ELEVENLABS_API_KEY` in Vercel project settings, then trigger a redeploy.

- [ ] **Step 3: Test the voice flow**

1. Open the Jarvis sidebar
2. Switch to "Voice" tab
3. Click the mic button — browser will ask for microphone permission (grant it)
4. Say: "Create a new deal for John Doe, submitting an offer on 6724 Cabana Del Sol at 390k"
5. Tap mic again to stop
6. Jarvis should process and respond asking for missing info (buyer/seller, close date)
7. Answer the follow-up
8. Jarvis should create the deal and confirm via voice
9. Check /deals — the new deal should be there

- [ ] **Step 4: Fix any issues**

```bash
git add roi-plus/ && git commit -m "fix: address voice interface testing issues" && git push
```
