"use client";

import { useRouter } from "next/navigation";
import { useListingContents } from "@/hooks/use-listings";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Plus, Image } from "lucide-react";

const CONTENT_BADGES = [
  { key: "mls_description", label: "MLS" },
  { key: "instagram_caption", label: "IG" },
  { key: "facebook_post", label: "FB" },
  { key: "tiktok_script", label: "TT" },
  { key: "email_campaign", label: "Email" },
  { key: "flyer_copy", label: "Flyer" },
  { key: "followup_sequence", label: "F/U" },
  { key: "tour_script", label: "Tour" },
] as const;

export function ListingList() {
  const { data: listings, isLoading, error } = useListingContents();
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <Skeleton key={i} className="h-16 w-full rounded-lg" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load listings: {error.message}
      </div>
    );
  }

  if (!listings || listings.length === 0) {
    return (
      <div className="flex min-h-[400px] flex-col items-center justify-center rounded-lg border border-dashed">
        <Image className="mb-3 h-10 w-10 text-muted-foreground/30" />
        <p className="text-sm font-medium text-muted-foreground">
          No listing content yet
        </p>
        <p className="mt-1 text-xs text-muted-foreground/60">
          Create your first listing content to get started.
        </p>
        <Button className="mt-4" onClick={() => router.push("/listings/new")}>
          <Plus className="mr-2 h-4 w-4" />
          Create Content
        </Button>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border">
      <table className="w-full">
        <thead>
          <tr className="border-b bg-muted/30">
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Property
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Price
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Content
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Created
            </th>
          </tr>
        </thead>
        <tbody>
          {(listings as any[]).map((listing: any) => {
            const propertyData = (listing.property_data as Record<string, any>) ?? {};
            const price = propertyData.price
              ? `$${Number(propertyData.price).toLocaleString()}`
              : "\u2014";
            const created = listing.created_at
              ? new Date(listing.created_at).toLocaleDateString()
              : "\u2014";

            return (
              <tr
                key={listing.id}
                className="cursor-pointer border-b transition-colors hover:bg-muted/20"
                onClick={() => router.push(`/listings/${listing.id}`)}
              >
                <td className="px-4 py-3">
                  <div className="font-medium">{listing.property_address}</div>
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {price}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {CONTENT_BADGES.map((badge) =>
                      listing[badge.key] ? (
                        <span
                          key={badge.key}
                          className="rounded bg-primary/10 px-1.5 py-0.5 text-[10px] font-medium text-primary"
                        >
                          {badge.label}
                        </span>
                      ) : null
                    )}
                  </div>
                </td>
                <td className="px-4 py-3 text-sm text-muted-foreground">
                  {created}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
