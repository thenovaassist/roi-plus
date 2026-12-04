"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { createClient } from "@/lib/supabase/client";
import { toast } from "sonner";

interface BrandingData {
  brand_name: string;
  brokerage: string;
  website: string;
  social_instagram: string;
  social_facebook: string;
  social_tiktok: string;
  license_number: string;
  tagline: string;
  brand_color_primary: string;
  brand_color_secondary: string;
}

const defaultBranding: BrandingData = {
  brand_name: "",
  brokerage: "",
  website: "",
  social_instagram: "",
  social_facebook: "",
  social_tiktok: "",
  license_number: "",
  tagline: "",
  brand_color_primary: "#000000",
  brand_color_secondary: "#ffffff",
};

export function BrandingForm() {
  const { user } = useAuth();
  const { data: profile } = useUser();
  const [saving, setSaving] = useState(false);
  const [branding, setBranding] = useState<BrandingData>(defaultBranding);

  useEffect(() => {
    if (profile?.preferences) {
      const prefs = profile.preferences as Record<string, any>;
      if (prefs.branding) {
        setBranding({ ...defaultBranding, ...prefs.branding });
      }
    }
  }, [profile?.preferences]);

  function update(field: keyof BrandingData, value: string) {
    setBranding((prev) => ({ ...prev, [field]: value }));
  }

  async function handleSave() {
    if (!user) return;
    setSaving(true);
    const supabase = createClient();
    const currentPrefs = (profile?.preferences as Record<string, unknown>) ?? {};
    const { error } = await supabase
      .from("users")
      .update({
        preferences: { ...currentPrefs, branding },
      } as any)
      .eq("id", user.id);

    if (error) {
      toast.error("Failed to save branding");
    } else {
      toast.success("Branding saved");
    }
    setSaving(false);
  }

  return (
    <Card className="max-w-lg">
      <CardHeader>
        <CardTitle>Agent Branding</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label>Brand Name</Label>
          <Input
            value={branding.brand_name}
            onChange={(e) => update("brand_name", e.target.value)}
            placeholder="The Aranda Group"
          />
        </div>
        <div className="space-y-2">
          <Label>Brokerage</Label>
          <Input
            value={branding.brokerage}
            onChange={(e) => update("brokerage", e.target.value)}
            placeholder="eXp Realty"
          />
        </div>
        <div className="space-y-2">
          <Label>Website</Label>
          <Input
            value={branding.website}
            onChange={(e) => update("website", e.target.value)}
            placeholder="www.yourdomain.com"
          />
        </div>
        <div className="grid grid-cols-3 gap-4">
          <div className="space-y-2">
            <Label>Instagram</Label>
            <Input
              value={branding.social_instagram}
              onChange={(e) => update("social_instagram", e.target.value)}
              placeholder="@handle"
            />
          </div>
          <div className="space-y-2">
            <Label>Facebook</Label>
            <Input
              value={branding.social_facebook}
              onChange={(e) => update("social_facebook", e.target.value)}
              placeholder="yourpage"
            />
          </div>
          <div className="space-y-2">
            <Label>TikTok</Label>
            <Input
              value={branding.social_tiktok}
              onChange={(e) => update("social_tiktok", e.target.value)}
              placeholder="@handle"
            />
          </div>
        </div>
        <div className="space-y-2">
          <Label>License Number</Label>
          <Input
            value={branding.license_number}
            onChange={(e) => update("license_number", e.target.value)}
            placeholder="12345678"
          />
        </div>
        <div className="space-y-2">
          <Label>Tagline</Label>
          <Input
            value={branding.tagline}
            onChange={(e) => update("tagline", e.target.value)}
            placeholder="Your El Paso Real Estate Expert"
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-2">
            <Label>Primary Color</Label>
            <div className="flex items-center gap-2">
              <Input
                type="color"
                value={branding.brand_color_primary}
                onChange={(e) => update("brand_color_primary", e.target.value)}
                className="h-10 w-14 cursor-pointer p-1"
              />
              <Input
                value={branding.brand_color_primary}
                onChange={(e) => update("brand_color_primary", e.target.value)}
                className="flex-1"
                placeholder="#000000"
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label>Secondary Color</Label>
            <div className="flex items-center gap-2">
              <Input
                type="color"
                value={branding.brand_color_secondary}
                onChange={(e) => update("brand_color_secondary", e.target.value)}
                className="h-10 w-14 cursor-pointer p-1"
              />
              <Input
                value={branding.brand_color_secondary}
                onChange={(e) => update("brand_color_secondary", e.target.value)}
                className="flex-1"
                placeholder="#ffffff"
              />
            </div>
          </div>
        </div>
        <Button onClick={handleSave} disabled={saving}>
          {saving ? "Saving..." : "Save Branding"}
        </Button>
      </CardContent>
    </Card>
  );
}
