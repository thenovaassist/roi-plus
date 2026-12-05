"use client";

import type { MarketProfile } from "@/lib/markets/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface MarketProfileViewProps {
  profile: MarketProfile;
}

function formatCurrency(n: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

export function MarketProfileView({ profile }: MarketProfileViewProps) {
  return (
    <div className="space-y-6">
      {/* Overview */}
      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-4">
            <div>
              <CardTitle className="text-xl">
                {profile.city}, {profile.state}
              </CardTitle>
              {profile.metro_area && (
                <p className="text-xs text-muted-foreground mt-1">{profile.metro_area}</p>
              )}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <p className="text-sm leading-relaxed text-foreground/80">
            {profile.market_overview}
          </p>
        </CardContent>
      </Card>

      {/* Key Stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card size="sm">
          <CardContent className="space-y-1">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              Median Price
            </div>
            <div className="text-lg font-semibold">
              {formatCurrency(profile.median_price)}
            </div>
          </CardContent>
        </Card>
        <Card size="sm">
          <CardContent className="space-y-1">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              Price / Sqft
            </div>
            <div className="text-lg font-semibold">
              {formatCurrency(profile.median_price_per_sqft)}
            </div>
          </CardContent>
        </Card>
        <Card size="sm">
          <CardContent className="space-y-1">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              Avg DOM
            </div>
            <div className="text-lg font-semibold">{profile.average_dom} days</div>
          </CardContent>
        </Card>
        <Card size="sm">
          <CardContent className="space-y-1">
            <div className="text-xs uppercase tracking-wide text-muted-foreground">
              YoY Appreciation
            </div>
            <div className="text-lg font-semibold">
              {profile.appreciation_yoy > 0 ? "+" : ""}
              {profile.appreciation_yoy}%
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Buyer Profiles */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Common Buyer Profiles</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {profile.buyer_profiles.map((b) => (
              <Badge key={b} variant="secondary" className="font-normal">
                {b}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Submarkets */}
      {profile.submarkets.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Submarkets</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {profile.submarkets.map((sm) => (
              <div
                key={sm.name}
                className="border-t pt-4 first:border-t-0 first:pt-0 space-y-2"
              >
                <div className="flex items-center justify-between gap-3">
                  <div className="font-medium">{sm.name}</div>
                  <div className="text-xs text-muted-foreground">{sm.price_range}</div>
                </div>
                <p className="text-xs text-muted-foreground">{sm.character}</p>
                <div className="flex flex-wrap gap-1.5">
                  {sm.key_areas.map((a) => (
                    <Badge key={a} variant="outline" className="font-normal text-xs">
                      {a}
                    </Badge>
                  ))}
                </div>
                <p className="text-xs text-foreground/70">
                  <span className="text-muted-foreground">Schools:</span> {sm.schools}
                </p>
                <p className="text-xs text-foreground/70">{sm.selling_points}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Common Features */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Common Home Features</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-2">
            {profile.common_features.map((f) => (
              <Badge key={f} variant="outline" className="font-normal">
                {f}
              </Badge>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* Talking Points */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Talking Points</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {Object.entries(profile.talking_points).map(([audience, text]) => (
            <div key={audience} className="space-y-1">
              <div className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                {audience}
              </div>
              <p className="text-sm text-foreground/80">{text}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
