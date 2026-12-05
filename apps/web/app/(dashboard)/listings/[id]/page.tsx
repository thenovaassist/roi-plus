"use client";

import { use } from "react";
import { useRouter } from "next/navigation";
import { useListingContent } from "@/hooks/use-listings";
import { ContentViewer } from "@/components/modules/listings/content-viewer";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

export default function ListingDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { data: content, isLoading, error } = useListingContent(id);
  const router = useRouter();

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-[400px] w-full" />
      </div>
    );
  }

  if (error || !content) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/listings")}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Studio
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Listing content not found"}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/listings")}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Studio
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {content.property_address}
          </h1>
        </div>
      </div>

      <ContentViewer content={content as Record<string, any>} />
    </div>
  );
}
