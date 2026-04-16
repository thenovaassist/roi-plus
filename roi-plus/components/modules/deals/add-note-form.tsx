"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useAddNote } from "@/hooks/use-activities";
import { Send } from "lucide-react";

interface AddNoteFormProps {
  entityType: "deal" | "contact";
  entityId: string;
}

export function AddNoteForm({ entityType, entityId }: AddNoteFormProps) {
  const [content, setContent] = useState("");
  const addNote = useAddNote(entityType, entityId);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!content.trim()) return;

    addNote.mutate(content.trim(), {
      onSuccess: () => setContent(""),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="flex gap-2">
      <input
        type="text"
        placeholder="Add a note..."
        value={content}
        onChange={(e) => setContent(e.target.value)}
        className="flex-1 rounded-lg border bg-background px-3 py-2 text-sm outline-none focus:ring-1 focus:ring-ring"
      />
      <Button
        type="submit"
        size="icon"
        disabled={addNote.isPending || !content.trim()}
      >
        <Send className="h-4 w-4" />
      </Button>
    </form>
  );
}
