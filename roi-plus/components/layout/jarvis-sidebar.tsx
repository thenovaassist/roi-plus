"use client";

import { Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";

interface JarvisSidebarProps {
  open: boolean;
  onClose: () => void;
}

export function JarvisSidebar({ open, onClose }: JarvisSidebarProps) {
  if (!open) return null;

  return (
    <aside className="flex h-screen w-80 flex-col border-l bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary">
            <Sparkles className="h-3.5 w-3.5 text-primary-foreground" />
          </div>
          <span className="text-sm font-semibold">Jarvis</span>
        </div>
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* Content — placeholder for Phase 3 */}
      <ScrollArea className="flex-1 p-4">
        <div className="space-y-4">
          <div className="rounded-lg border border-dashed p-4 text-center">
            <Sparkles className="mx-auto mb-2 h-8 w-8 text-muted-foreground/40" />
            <p className="text-sm text-muted-foreground">
              Jarvis intelligence coming soon.
            </p>
            <p className="mt-1 text-xs text-muted-foreground/60">
              Proactive insights, quick actions, and workflows will appear here.
            </p>
          </div>
        </div>
      </ScrollArea>

      {/* Input — placeholder for natural language commands */}
      <div className="border-t p-3">
        <div className="flex items-center gap-2 rounded-lg border bg-background px-3 py-2">
          <input
            type="text"
            placeholder="Ask Jarvis anything..."
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
            disabled
          />
        </div>
      </div>
    </aside>
  );
}
