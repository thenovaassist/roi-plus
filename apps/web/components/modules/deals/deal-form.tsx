"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useCreateDeal } from "@/hooks/use-deals";
import { createDealSchema, type CreateDealInput } from "@/lib/deals/schemas";
import { toast } from "sonner";

export function DealForm() {
  const router = useRouter();
  const createDeal = useCreateDeal();

  const [formData, setFormData] = useState<Partial<CreateDealInput>>({
    type: "buyer",
    property_address: "",
  });

  function updateField<K extends keyof CreateDealInput>(key: K, value: CreateDealInput[K]) {
    setFormData((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    const result = createDealSchema.safeParse(formData);
    if (!result.success) {
      const firstError = result.error.issues[0];
      toast.error(firstError?.message ?? "Invalid form data");
      return;
    }

    createDeal.mutate(result.data, {
      onSuccess: (deal) => {
        router.push(`/deals/${deal.id}/dates`);
      },
    });
  }

  return (
    <form onSubmit={handleSubmit} className="mx-auto max-w-2xl space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Deal Type</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex gap-2">
            {(["buyer", "seller", "dual"] as const).map((type) => (
              <Button
                key={type}
                type="button"
                variant={formData.type === type ? "default" : "outline"}
                onClick={() => updateField("type", type)}
                className="flex-1 capitalize"
              >
                {type}
              </Button>
            ))}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Client</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="client-first">First Name *</Label>
              <Input
                id="client-first"
                placeholder="John"
                value={formData.client_first_name ?? ""}
                onChange={(e) => updateField("client_first_name", e.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="client-last">Last Name</Label>
              <Input
                id="client-last"
                placeholder="Smith"
                value={formData.client_last_name ?? ""}
                onChange={(e) => updateField("client_last_name", e.target.value)}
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
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Financials</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label htmlFor="price">Contract Price</Label>
              <Input
                id="price"
                type="number"
                placeholder="350000"
                value={formData.contract_price ?? ""}
                onChange={(e) => updateField("contract_price", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="earnest">Earnest Money</Label>
              <Input
                id="earnest"
                type="number"
                placeholder="5000"
                value={formData.earnest_money ?? ""}
                onChange={(e) => updateField("earnest_money", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="option">Option Fee</Label>
              <Input
                id="option"
                type="number"
                placeholder="500"
                value={formData.option_fee ?? ""}
                onChange={(e) => updateField("option_fee", e.target.value ? Number(e.target.value) : undefined)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Key Dates</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="contract-date">Contract Date</Label>
              <Input
                id="contract-date"
                type="date"
                value={formData.contract_date ?? ""}
                onChange={(e) => updateField("contract_date", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="close-date">Projected Close Date</Label>
              <Input
                id="close-date"
                type="date"
                value={formData.projected_close_date ?? ""}
                onChange={(e) => updateField("projected_close_date", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex justify-end gap-3">
        <Button type="button" variant="outline" onClick={() => router.back()}>
          Cancel
        </Button>
        <Button type="submit" disabled={createDeal.isPending}>
          {createDeal.isPending ? "Creating..." : "Create Deal"}
        </Button>
      </div>
    </form>
  );
}
