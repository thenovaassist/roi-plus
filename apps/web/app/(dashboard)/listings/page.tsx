import Link from "next/link";
import { ListingList } from "@/components/modules/listings/listing-list";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";

export default function ListingsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Listing Studio
          </h1>
          <p className="text-sm text-muted-foreground">
            Generate branded marketing content for every listing.
          </p>
        </div>
        <Link href="/listings/new">
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            Create Content
          </Button>
        </Link>
      </div>
      <ListingList />
    </div>
  );
}
