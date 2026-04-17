"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";
import { MarketWizard } from "./market-wizard";
import type { MarketProfile } from "@/lib/markets/types";
import { toast } from "sonner";

interface AddMarketDialogProps {
  onSaved?: () => void;
}

export function AddMarketDialog({ onSaved }: AddMarketDialogProps) {
  const [open, setOpen] = useState(false);

  async function handleComplete(args: {
    city: string;
    state: string;
    submarkets: string[];
    profile: MarketProfile;
  }) {
    const res = await fetch("/api/markets/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        market: {
          city: args.city,
          state: args.state,
          submarkets: args.submarkets,
          profile: args.profile,
        },
      }),
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      toast.error(data.error ?? "Failed to save market");
      return;
    }
    toast.success(`${args.city}, ${args.state} saved`);
    setOpen(false);
    onSaved?.();
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button />}>
        <Plus className="mr-2 h-4 w-4" />
        Add market
      </DialogTrigger>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-2xl">
        <MarketWizard onComplete={handleComplete} completeLabel="Save market" />
      </DialogContent>
    </Dialog>
  );
}
