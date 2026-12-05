"use client";

import { use, useState } from "react";
import { useRouter } from "next/navigation";
import { useMilestones, useUpdateMilestone } from "@/hooks/use-deal";
import { useDeal } from "@/hooks/use-deal";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Calendar, ArrowRight } from "lucide-react";
import { toast } from "sonner";

export default function SetDatesPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: deal } = useDeal(id);
  const { data: milestones, isLoading } = useMilestones(id);
  const updateMilestone = useUpdateMilestone(id);
  const router = useRouter();
  const [dates, setDates] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  function handleDateChange(milestoneId: string, date: string) {
    setDates((prev) => ({ ...prev, [milestoneId]: date }));
  }

  async function handleSaveAll() {
    setSaving(true);
    const entries = Object.entries(dates).filter(([_, date]) => date);

    try {
      for (const [milestoneId, date] of entries) {
        await updateMilestone.mutateAsync({
          id: milestoneId,
          input: { milestone_date: date },
        });
      }
      toast.success(`${entries.length} milestone dates saved`);
      router.push(`/deals/${id}`);
    } catch (error) {
      toast.error("Failed to save some dates");
    } finally {
      setSaving(false);
    }
  }

  if (isLoading) {
    return <div className="flex items-center justify-center min-h-[400px] text-muted-foreground">Loading milestones...</div>;
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Set Key Dates</h1>
        <p className="text-sm text-muted-foreground">
          {deal?.property_address ?? "New Deal"} — Enter dates for each milestone to stay on track.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Calendar className="h-5 w-5" />
            Milestone Dates
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {milestones?.map((milestone: any) => (
            <div key={milestone.id} className="flex items-center gap-4">
              <label className="flex-1 text-sm font-medium" htmlFor={`date-${milestone.id}`}>
                {milestone.label}
              </label>
              <Input
                id={`date-${milestone.id}`}
                type="date"
                className="w-48"
                value={dates[milestone.id] ?? milestone.milestone_date ?? ""}
                onChange={(e) => handleDateChange(milestone.id, e.target.value)}
              />
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="flex justify-between">
        <Button variant="outline" onClick={() => router.push(`/deals/${id}`)}>
          Skip for now
        </Button>
        <Button onClick={handleSaveAll} disabled={saving || Object.keys(dates).length === 0}>
          {saving ? "Saving..." : "Save Dates & Continue"}
          <ArrowRight className="ml-2 h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
