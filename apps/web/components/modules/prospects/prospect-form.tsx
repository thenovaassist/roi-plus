"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useCreateProspect } from "@/hooks/use-prospects";
import { createProspectSchema, type CreateProspectInput } from "@/lib/prospects/schemas";
import { toast } from "sonner";

const sourceOptions = [
  { value: "expired", label: "Expired Listing" },
  { value: "fsbo", label: "FSBO" },
  { value: "pre_foreclosure", label: "Pre-Foreclosure" },
  { value: "equity_search", label: "High Equity" },
  { value: "absentee", label: "Absentee Owner" },
  { value: "manual", label: "Manual / Other" },
] as const;

const motivationOptions = [
  "vacant",
  "absentee",
  "tax_delinquent",
  "code_violation",
  "inherited",
  "divorce",
  "job_relocation",
  "downsizing",
  "tired_landlord",
];

export function ProspectForm() {
  const router = useRouter();
  const createProspect = useCreateProspect();

  const [formData, setFormData] = useState<Partial<CreateProspectInput>>({
    source: "manual",
    motivation_signals: [],
  });

  function updateField<K extends keyof CreateProspectInput>(key: K, value: CreateProspectInput[K]) {
    setFormData((prev) => ({ ...prev, [key]: value }));
  }

  function toggleSignal(signal: string) {
    setFormData((prev) => {
      const current = prev.motivation_signals ?? [];
      const next = current.includes(signal)
        ? current.filter((s) => s !== signal)
        : [...current, signal];
      return { ...prev, motivation_signals: next };
    });
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const result = createProspectSchema.safeParse(formData);
    if (!result.success) {
      const firstError = result.error.issues[0];
      toast.error(firstError?.message ?? "Invalid form data");
      return;
    }

    createProspect.mutate(result.data, {
      onSuccess: () => {
        router.push("/prospects");
      },
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Owner Info</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="owner-first">First Name *</Label>
              <Input
                id="owner-first"
                placeholder="John"
                value={formData.owner_first_name ?? ""}
                onChange={(e) => updateField("owner_first_name", e.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="owner-last">Last Name</Label>
              <Input
                id="owner-last"
                placeholder="Smith"
                value={formData.owner_last_name ?? ""}
                onChange={(e) => updateField("owner_last_name", e.target.value)}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="phone">Phone</Label>
              <Input
                id="phone"
                type="tel"
                placeholder="(915) 555-0123"
                value={formData.owner_phone ?? ""}
                onChange={(e) => updateField("owner_phone", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                placeholder="john@example.com"
                value={formData.owner_email ?? ""}
                onChange={(e) => updateField("owner_email", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Property</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="address">Property Address *</Label>
            <Input
              id="address"
              placeholder="123 Main St"
              value={formData.property_address ?? ""}
              onChange={(e) => updateField("property_address", e.target.value)}
              required
            />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label htmlFor="city">City</Label>
              <Input
                id="city"
                placeholder="El Paso"
                value={formData.city ?? ""}
                onChange={(e) => updateField("city", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="state">State</Label>
              <Input
                id="state"
                placeholder="TX"
                value={formData.state ?? ""}
                onChange={(e) => updateField("state", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="zip">ZIP</Label>
              <Input
                id="zip"
                placeholder="79901"
                value={formData.zip ?? ""}
                onChange={(e) => updateField("zip", e.target.value)}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="value">Estimated Value</Label>
              <Input
                id="value"
                type="number"
                placeholder="350000"
                value={formData.estimated_value ?? ""}
                onChange={(e) => updateField("estimated_value", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="equity">Equity %</Label>
              <Input
                id="equity"
                type="number"
                placeholder="75"
                value={formData.equity_percent ?? ""}
                onChange={(e) => updateField("equity_percent", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Source</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {sourceOptions.map((opt) => (
              <Button
                key={opt.value}
                type="button"
                variant={formData.source === opt.value ? "default" : "outline"}
                size="sm"
                onClick={() => updateField("source", opt.value)}
              >
                {opt.label}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Motivation Signals</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {motivationOptions.map((signal) => (
              <Button
                key={signal}
                type="button"
                variant={formData.motivation_signals?.includes(signal) ? "default" : "outline"}
                size="sm"
                onClick={() => toggleSignal(signal)}
                className="capitalize"
              >
                {signal.replace(/_/g, " ")}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      <div className="flex justify-end gap-3">
        <Button type="button" variant="outline" onClick={() => router.back()}>
          Cancel
        </Button>
        <Button type="submit" disabled={createProspect.isPending}>
          {createProspect.isPending ? "Adding..." : "Add Prospect"}
        </Button>
      </div>
    </form>
  );
}
