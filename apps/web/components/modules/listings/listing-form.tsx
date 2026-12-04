"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useDeals } from "@/hooks/use-deals";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";

interface PropertyFormData {
  deal_id?: string;
  address: string;
  city: string;
  state: string;
  zip: string;
  price: string;
  beds: string;
  baths: string;
  sqft: string;
  year_built: string;
  property_type: string;
  key_features: string;
  neighborhood: string;
  open_house_date: string;
}

const PROPERTY_TYPES = [
  { value: "sfr", label: "Single Family" },
  { value: "condo", label: "Condo" },
  { value: "townhouse", label: "Townhouse" },
  { value: "multi", label: "Multi-Family" },
];

const initialFormData: PropertyFormData = {
  address: "",
  city: "",
  state: "",
  zip: "",
  price: "",
  beds: "",
  baths: "",
  sqft: "",
  year_built: "",
  property_type: "sfr",
  key_features: "",
  neighborhood: "",
  open_house_date: "",
};

export function ListingForm() {
  const router = useRouter();
  const { data: deals } = useDeals("all");
  const [formData, setFormData] = useState<PropertyFormData>(initialFormData);
  const [isGenerating, setIsGenerating] = useState(false);

  function updateField<K extends keyof PropertyFormData>(key: K, value: PropertyFormData[K]) {
    setFormData((prev) => ({ ...prev, [key]: value }));
  }

  function handleDealSelect(dealId: string) {
    if (!dealId) {
      setFormData({ ...initialFormData });
      return;
    }

    const deal = (deals as any[])?.find((d: any) => d.id === dealId);
    if (!deal) return;

    setFormData((prev) => ({
      ...prev,
      deal_id: dealId,
      address: deal.property_address ?? "",
      city: deal.city ?? "",
      state: deal.state ?? "",
      zip: deal.zip ?? "",
      price: deal.contract_price ? String(deal.contract_price) : "",
      beds: deal.beds ? String(deal.beds) : prev.beds,
      baths: deal.baths ? String(deal.baths) : prev.baths,
    }));
  }

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();

    if (!formData.address.trim()) {
      toast.error("Property address is required");
      return;
    }

    setIsGenerating(true);

    try {
      const property: Record<string, unknown> = {
        address: formData.address,
        city: formData.city || undefined,
        state: formData.state || undefined,
        zip: formData.zip || undefined,
        price: formData.price ? Number(formData.price) : undefined,
        beds: formData.beds ? Number(formData.beds) : undefined,
        baths: formData.baths ? Number(formData.baths) : undefined,
        sqft: formData.sqft ? Number(formData.sqft) : undefined,
        year_built: formData.year_built ? Number(formData.year_built) : undefined,
        property_type: formData.property_type || undefined,
        key_features: formData.key_features || undefined,
        neighborhood: formData.neighborhood || undefined,
        open_house_date: formData.open_house_date || undefined,
      };

      const res = await fetch("/api/listings/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          property,
          deal_id: formData.deal_id || undefined,
        }),
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.error ?? "Generation failed");
      }

      const result = await res.json();
      toast.success("Content generated successfully!");
      router.push(`/listings/${result.id}`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to generate content");
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <form onSubmit={handleGenerate} className="mx-auto max-w-2xl space-y-6">
      {/* Pull from Deal */}
      <Card>
        <CardHeader>
          <CardTitle>Property Source</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            <Label htmlFor="deal-select">Pull from Deal</Label>
            <select
              id="deal-select"
              className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              value={formData.deal_id ?? ""}
              onChange={(e) => handleDealSelect(e.target.value)}
            >
              <option value="">Manual entry</option>
              {(deals as any[])?.map((deal: any) => (
                <option key={deal.id} value={deal.id}>
                  {deal.property_address}
                  {deal.contract_price ? ` — $${Number(deal.contract_price).toLocaleString()}` : ""}
                </option>
              ))}
            </select>
            <p className="text-xs text-muted-foreground">
              Select a deal to auto-fill property details, or enter manually below.
            </p>
          </div>
        </CardContent>
      </Card>

      {/* Property Details */}
      <Card>
        <CardHeader>
          <CardTitle>Property Details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="address">Property Address *</Label>
            <Input
              id="address"
              placeholder="123 Desert Wind Dr"
              value={formData.address}
              onChange={(e) => updateField("address", e.target.value)}
              required
            />
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div className="space-y-2">
              <Label htmlFor="city">City</Label>
              <Input
                id="city"
                placeholder="El Paso"
                value={formData.city}
                onChange={(e) => updateField("city", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="state">State</Label>
              <Input
                id="state"
                placeholder="TX"
                value={formData.state}
                onChange={(e) => updateField("state", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="zip">ZIP</Label>
              <Input
                id="zip"
                placeholder="79901"
                value={formData.zip}
                onChange={(e) => updateField("zip", e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-2">
              <Label htmlFor="price">Price</Label>
              <Input
                id="price"
                type="number"
                placeholder="350000"
                value={formData.price}
                onChange={(e) => updateField("price", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="property-type">Property Type</Label>
              <select
                id="property-type"
                className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                value={formData.property_type}
                onChange={(e) => updateField("property_type", e.target.value)}
              >
                {PROPERTY_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-4 gap-4">
            <div className="space-y-2">
              <Label htmlFor="beds">Beds</Label>
              <Input
                id="beds"
                type="number"
                placeholder="3"
                value={formData.beds}
                onChange={(e) => updateField("beds", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="baths">Baths</Label>
              <Input
                id="baths"
                type="number"
                placeholder="2"
                value={formData.baths}
                onChange={(e) => updateField("baths", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="sqft">Sq Ft</Label>
              <Input
                id="sqft"
                type="number"
                placeholder="1800"
                value={formData.sqft}
                onChange={(e) => updateField("sqft", e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="year-built">Year Built</Label>
              <Input
                id="year-built"
                type="number"
                placeholder="2005"
                value={formData.year_built}
                onChange={(e) => updateField("year_built", e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Content Inputs */}
      <Card>
        <CardHeader>
          <CardTitle>Selling Points</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="key-features">Key Features</Label>
            <textarea
              id="key-features"
              className="flex min-h-[80px] w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              placeholder="Updated kitchen, mountain views, new roof 2024, open floor plan..."
              value={formData.key_features}
              onChange={(e) => updateField("key_features", e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="neighborhood">Neighborhood Highlights</Label>
            <textarea
              id="neighborhood"
              className="flex min-h-[80px] w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              placeholder="Close to Coronado High School, 5 min to I-10, new HEB nearby..."
              value={formData.neighborhood}
              onChange={(e) => updateField("neighborhood", e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="open-house">Open House Date/Time (optional)</Label>
            <Input
              id="open-house"
              type="datetime-local"
              value={formData.open_house_date}
              onChange={(e) => updateField("open_house_date", e.target.value)}
            />
          </div>
        </CardContent>
      </Card>

      {/* Actions */}
      <div className="flex justify-end gap-3">
        <Button type="button" variant="outline" onClick={() => router.back()}>
          Cancel
        </Button>
        <Button type="submit" disabled={isGenerating}>
          {isGenerating ? (
            <>
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              Generating 8 content types...
            </>
          ) : (
            <>
              <Sparkles className="mr-2 h-4 w-4" />
              Generate All Content
            </>
          )}
        </Button>
      </div>
    </form>
  );
}
