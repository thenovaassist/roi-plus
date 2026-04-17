"use client";

import { useState } from "react";
import { useUser } from "@/hooks/use-user";
import { useQueryClient } from "@tanstack/react-query";
import type { UserMarket } from "@/lib/markets/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MapPin, Trash2, Edit2, Star } from "lucide-react";
import { MarketProfileView } from "./market-profile-view";
import { AddMarketDialog } from "./add-market-dialog";
import { toast } from "sonner";

export function MarketList() {
  const { data: profile, refetch } = useUser();
  const queryClient = useQueryClient();
  const [expanded, setExpanded] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [editNotes, setEditNotes] = useState<string>("");
  const [editCity, setEditCity] = useState<string>("");
  const [editState, setEditState] = useState<string>("");
  const [busy, setBusy] = useState(false);

  const prefs = (profile?.preferences as Record<string, any>) ?? {};
  const marketsPrefs = prefs.markets ?? { markets: [] };
  const markets: UserMarket[] = marketsPrefs.markets ?? [];
  const primaryId = marketsPrefs.primary_market_id;

  async function refreshUser() {
    await queryClient.invalidateQueries({ queryKey: ["user-profile"] });
    await refetch();
  }

  async function handleDelete(id: string) {
    if (!confirm("Delete this market? This can't be undone.")) return;
    setBusy(true);
    const res = await fetch(`/api/markets/${id}`, { method: "DELETE" });
    if (!res.ok) {
      toast.error("Failed to delete market");
    } else {
      toast.success("Market deleted");
      await refreshUser();
    }
    setBusy(false);
  }

  async function handleSetPrimary(m: UserMarket) {
    setBusy(true);
    const res = await fetch("/api/markets/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        market: { ...m, is_primary: true },
      }),
    });
    if (!res.ok) {
      toast.error("Failed to update primary market");
    } else {
      toast.success("Primary market updated");
      await refreshUser();
    }
    setBusy(false);
  }

  function startEdit(m: UserMarket) {
    setEditing(m.id);
    setEditNotes(m.custom_notes ?? "");
    setEditCity(m.city);
    setEditState(m.state);
  }

  async function saveEdit(m: UserMarket) {
    setBusy(true);
    const res = await fetch("/api/markets/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        market: {
          ...m,
          city: editCity,
          state: editState,
          custom_notes: editNotes,
        },
      }),
    });
    if (!res.ok) {
      toast.error("Failed to save");
    } else {
      toast.success("Market updated");
      setEditing(null);
      await refreshUser();
    }
    setBusy(false);
  }

  if (markets.length === 0) {
    return (
      <div className="space-y-4">
        <Card>
          <CardContent className="py-10">
            <div className="flex flex-col items-center text-center space-y-3">
              <div className="rounded-full bg-muted p-3">
                <MapPin className="h-5 w-5 text-muted-foreground" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-medium">No markets yet</p>
                <p className="text-sm text-muted-foreground max-w-sm">
                  Add the city and submarkets you work in so Jarvis can generate personalized insights and talking points.
                </p>
              </div>
              <AddMarketDialog onSaved={refreshUser} />
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {markets.map((m) => {
        const isPrimary = m.id === primaryId;
        const isExpanded = expanded === m.id;
        const isEditing = editing === m.id;
        return (
          <Card key={m.id}>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <CardTitle className="flex items-center gap-2">
                    <MapPin className="h-4 w-4 text-muted-foreground" />
                    {isEditing ? (
                      <div className="flex gap-2">
                        <Input
                          value={editCity}
                          onChange={(e) => setEditCity(e.target.value)}
                          className="h-8 w-40"
                        />
                        <Input
                          value={editState}
                          onChange={(e) => setEditState(e.target.value.toUpperCase())}
                          maxLength={2}
                          className="h-8 w-16"
                        />
                      </div>
                    ) : (
                      <span>
                        {m.city}, {m.state}
                      </span>
                    )}
                    {isPrimary && (
                      <Badge variant="default" className="gap-1 text-xs">
                        <Star className="h-3 w-3" />
                        Primary
                      </Badge>
                    )}
                  </CardTitle>
                  <p className="text-xs text-muted-foreground line-clamp-1">
                    {m.profile.market_overview}
                  </p>
                </div>
                <div className="flex gap-1">
                  {!isPrimary && !isEditing && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleSetPrimary(m)}
                      disabled={busy}
                    >
                      <Star className="h-4 w-4" />
                    </Button>
                  )}
                  {!isEditing && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => startEdit(m)}
                    >
                      <Edit2 className="h-4 w-4" />
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete(m.id)}
                    disabled={busy}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-2 text-xs text-muted-foreground">
                <span>
                  <span className="font-medium text-foreground">
                    ${m.profile.median_price.toLocaleString()}
                  </span>{" "}
                  median
                </span>
                <span>·</span>
                <span>
                  <span className="font-medium text-foreground">
                    {m.profile.average_dom}
                  </span>{" "}
                  avg DOM
                </span>
                <span>·</span>
                <span>
                  <span className="font-medium text-foreground">
                    {m.profile.appreciation_yoy}%
                  </span>{" "}
                  YoY
                </span>
                {m.submarkets.length > 0 && (
                  <>
                    <span>·</span>
                    <span>{m.submarkets.length} submarkets</span>
                  </>
                )}
              </div>

              {isEditing ? (
                <div className="space-y-3 rounded-md border p-3">
                  <div className="space-y-2">
                    <Label>Your notes</Label>
                    <Textarea
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                      placeholder="Personal notes about this market — strategies, buyer sources, unique insights..."
                      rows={4}
                    />
                  </div>
                  <div className="flex justify-end gap-2">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setEditing(null)}
                      disabled={busy}
                    >
                      Cancel
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => saveEdit(m)}
                      disabled={busy}
                    >
                      {busy ? "Saving..." : "Save"}
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  {m.custom_notes && (
                    <div className="rounded-md bg-muted/50 p-2 text-xs text-foreground/80">
                      <span className="text-muted-foreground">Notes: </span>
                      {m.custom_notes}
                    </div>
                  )}
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setExpanded(isExpanded ? null : m.id)}
                  >
                    {isExpanded ? "Hide details" : "View profile"}
                  </Button>
                </>
              )}

              {isExpanded && !isEditing && (
                <div className="pt-3">
                  <MarketProfileView profile={m.profile} />
                </div>
              )}
            </CardContent>
          </Card>
        );
      })}

      <div className="flex justify-center pt-2">
        <AddMarketDialog onSaved={refreshUser} />
      </div>
    </div>
  );
}
