"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Loader2, X, Sparkles } from "lucide-react";
import { MarketProfileView } from "./market-profile-view";
import type { MarketProfile } from "@/lib/markets/types";
import { toast } from "sonner";

interface MarketWizardProps {
  onComplete: (args: { city: string; state: string; submarkets: string[]; profile: MarketProfile }) => void | Promise<void>;
  onSkip?: () => void;
  skipLabel?: string;
  completeLabel?: string;
}

type Step = "location" | "submarkets" | "generating" | "review";

export function MarketWizard({
  onComplete,
  onSkip,
  skipLabel = "Skip for now",
  completeLabel = "Looks good",
}: MarketWizardProps) {
  const [step, setStep] = useState<Step>("location");
  const [city, setCity] = useState("");
  const [state, setState] = useState("");
  const [submarketInput, setSubmarketInput] = useState("");
  const [submarkets, setSubmarkets] = useState<string[]>([]);
  const [profile, setProfile] = useState<MarketProfile | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function parseCityState(input: string) {
    // Accept "El Paso, TX" format or just rely on separate fields
    const match = input.match(/^(.+?),\s*([A-Za-z]{2})$/);
    if (match) {
      setCity(match[1].trim());
      setState(match[2].trim().toUpperCase());
    }
  }

  function addSubmarket() {
    const trimmed = submarketInput.trim();
    if (trimmed && !submarkets.includes(trimmed)) {
      setSubmarkets([...submarkets, trimmed]);
      setSubmarketInput("");
    }
  }

  function removeSubmarket(s: string) {
    setSubmarkets(submarkets.filter((m) => m !== s));
  }

  async function handleGenerate() {
    if (!city || !state) {
      toast.error("Please enter a city and state");
      return;
    }
    setStep("generating");
    setError(null);
    try {
      const res = await fetch("/api/markets/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ city, state, submarkets }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error ?? "Generation failed");
      setProfile(data.profile as MarketProfile);
      setStep("review");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed");
      setStep("submarkets");
    }
  }

  async function handleComplete() {
    if (!profile) return;
    setSaving(true);
    try {
      await onComplete({ city, state, submarkets, profile });
    } finally {
      setSaving(false);
    }
  }

  if (step === "location") {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-xl font-semibold tracking-tight">Where do you work?</h2>
          <p className="text-sm text-muted-foreground">
            Jarvis uses your market to give you personalized insights, talking points, and buyer profiles.
          </p>
        </div>
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-2 space-y-2">
            <Label htmlFor="city">City</Label>
            <Input
              id="city"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              onBlur={(e) => parseCityState(e.target.value)}
              placeholder="El Paso"
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="state">State</Label>
            <Input
              id="state"
              value={state}
              onChange={(e) => setState(e.target.value.toUpperCase())}
              placeholder="TX"
              maxLength={2}
            />
          </div>
        </div>
        <div className="flex items-center justify-between gap-3 pt-2">
          {onSkip ? (
            <Button variant="ghost" onClick={onSkip}>
              {skipLabel}
            </Button>
          ) : <span />}
          <Button
            onClick={() => setStep("submarkets")}
            disabled={!city || state.length !== 2}
          >
            Continue
          </Button>
        </div>
      </div>
    );
  }

  if (step === "submarkets") {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-xl font-semibold tracking-tight">Which submarkets do you serve?</h2>
          <p className="text-sm text-muted-foreground">
            Add the neighborhoods, cities, or areas you specialize in. Leave blank to let Jarvis pick the top areas.
          </p>
        </div>
        <div className="space-y-3">
          <div className="flex gap-2">
            <Input
              value={submarketInput}
              onChange={(e) => setSubmarketInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addSubmarket();
                }
              }}
              placeholder="e.g. East El Paso, Horizon City, Far East"
            />
            <Button variant="outline" onClick={addSubmarket} disabled={!submarketInput.trim()}>
              Add
            </Button>
          </div>
          {submarkets.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {submarkets.map((s) => (
                <Badge key={s} variant="secondary" className="gap-1 pr-1 font-normal">
                  {s}
                  <button
                    type="button"
                    onClick={() => removeSubmarket(s)}
                    className="ml-0.5 rounded hover:bg-foreground/10"
                  >
                    <X className="h-3 w-3" />
                  </button>
                </Badge>
              ))}
            </div>
          )}
        </div>
        {error && (
          <p className="text-sm text-destructive">{error}</p>
        )}
        <div className="flex items-center justify-between gap-3 pt-2">
          <Button variant="ghost" onClick={() => setStep("location")}>
            Back
          </Button>
          <Button onClick={handleGenerate}>
            <Sparkles className="mr-2 h-4 w-4" />
            Generate profile
          </Button>
        </div>
      </div>
    );
  }

  if (step === "generating") {
    return (
      <div className="flex flex-col items-center justify-center space-y-4 py-12 text-center">
        <Loader2 className="h-10 w-10 animate-spin text-muted-foreground" />
        <div className="space-y-1">
          <p className="text-base font-medium">Building your market profile</p>
          <p className="text-sm text-muted-foreground">
            Jarvis is researching {city}, {state}. This takes 10–20 seconds.
          </p>
        </div>
      </div>
    );
  }

  if (step === "review" && profile) {
    return (
      <div className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-xl font-semibold tracking-tight">Review your market</h2>
          <p className="text-sm text-muted-foreground">
            You can edit this anytime from Settings. Save it to give Jarvis context.
          </p>
        </div>
        <MarketProfileView profile={profile} />
        <div className="flex items-center justify-between gap-3 pt-2">
          <Button
            variant="ghost"
            onClick={() => setStep("submarkets")}
            disabled={saving}
          >
            Regenerate
          </Button>
          <Button onClick={handleComplete} disabled={saving}>
            {saving ? "Saving..." : completeLabel}
          </Button>
        </div>
      </div>
    );
  }

  return null;
}
