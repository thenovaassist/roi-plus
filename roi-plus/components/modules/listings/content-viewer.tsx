"use client";

import { useState } from "react";
import { useUpdateListingContent } from "@/hooks/use-listings";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Copy, RefreshCw, Pencil, Save, Loader2 } from "lucide-react";
import { toast } from "sonner";

const CONTENT_TABS = [
  { key: "mls_description", label: "MLS", shortLabel: "MLS" },
  { key: "instagram_caption", label: "Instagram", shortLabel: "IG" },
  { key: "facebook_post", label: "Facebook", shortLabel: "FB" },
  { key: "tiktok_script", label: "TikTok", shortLabel: "TT" },
  { key: "email_campaign", label: "Email", shortLabel: "Email" },
  { key: "flyer_copy", label: "Flyer", shortLabel: "Flyer" },
  { key: "followup_sequence", label: "Follow-up", shortLabel: "F/U" },
  { key: "tour_script", label: "Tour Script", shortLabel: "Tour" },
] as const;

type ContentKey = (typeof CONTENT_TABS)[number]["key"];

interface ContentViewerProps {
  content: Record<string, any>;
}

export function ContentViewer({ content }: ContentViewerProps) {
  const [activeTab, setActiveTab] = useState<ContentKey>("mls_description");
  const [editMode, setEditMode] = useState(false);
  const [editText, setEditText] = useState("");
  const [isRegenerating, setIsRegenerating] = useState(false);
  const updateContent = useUpdateListingContent();

  const currentText = content[activeTab] as string | null;

  function handleTabChange(key: ContentKey) {
    setActiveTab(key);
    setEditMode(false);
    setEditText("");
  }

  async function handleCopy() {
    if (!currentText) return;
    await navigator.clipboard.writeText(currentText);
    toast.success("Copied!");
  }

  function handleEditToggle() {
    if (editMode) {
      setEditMode(false);
      setEditText("");
    } else {
      setEditMode(true);
      setEditText(currentText ?? "");
    }
  }

  function handleSave() {
    updateContent.mutate(
      { id: content.id, updates: { [activeTab]: editText } },
      { onSuccess: () => setEditMode(false) }
    );
  }

  async function handleRegenerate() {
    setIsRegenerating(true);
    try {
      const res = await fetch(`/api/listings/${content.id}/regenerate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content_type: activeTab }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.error ?? "Regeneration failed");
      }

      const result = await res.json();
      // Update local content with new value
      content[activeTab] = result.content;
      toast.success("Content regenerated!");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to regenerate");
    } finally {
      setIsRegenerating(false);
    }
  }

  const activeTabInfo = CONTENT_TABS.find((t) => t.key === activeTab);

  return (
    <div className="space-y-4">
      {/* Tab bar */}
      <div className="flex flex-wrap gap-1 rounded-lg border bg-muted/30 p-1">
        {CONTENT_TABS.map((tab) => {
          const hasContent = !!content[tab.key];
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => handleTabChange(tab.key)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === tab.key
                  ? "bg-background text-foreground shadow-sm"
                  : hasContent
                    ? "text-muted-foreground hover:bg-background/50 hover:text-foreground"
                    : "text-muted-foreground/40 hover:bg-background/30"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Content area */}
      <Card>
        <CardContent className="pt-6">
          {/* Action buttons */}
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-sm font-medium text-muted-foreground">
              {activeTabInfo?.label}
            </h3>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={handleCopy}
                disabled={!currentText}
              >
                <Copy className="mr-1.5 h-3.5 w-3.5" />
                Copy
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleEditToggle}
                disabled={!currentText && !editMode}
              >
                <Pencil className="mr-1.5 h-3.5 w-3.5" />
                {editMode ? "Cancel" : "Edit"}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={handleRegenerate}
                disabled={isRegenerating}
              >
                {isRegenerating ? (
                  <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                ) : (
                  <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                )}
                Regenerate
              </Button>
            </div>
          </div>

          {/* Content display */}
          {editMode ? (
            <div className="space-y-3">
              <textarea
                className="flex min-h-[300px] w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                value={editText}
                onChange={(e) => setEditText(e.target.value)}
              />
              <div className="flex justify-end">
                <Button
                  size="sm"
                  onClick={handleSave}
                  disabled={updateContent.isPending}
                >
                  {updateContent.isPending ? (
                    <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Save className="mr-1.5 h-3.5 w-3.5" />
                  )}
                  Save
                </Button>
              </div>
            </div>
          ) : currentText ? (
            <div className="whitespace-pre-wrap rounded-md bg-muted/20 p-4 text-sm leading-relaxed">
              {currentText}
            </div>
          ) : (
            <div className="flex min-h-[200px] items-center justify-center rounded-md border border-dashed">
              <p className="text-sm text-muted-foreground">
                Not generated yet. Click Regenerate to create this content.
              </p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
