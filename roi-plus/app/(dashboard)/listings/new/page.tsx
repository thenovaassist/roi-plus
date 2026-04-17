import Link from "next/link";
import { ListingForm } from "@/components/modules/listings/listing-form";
import { Button } from "@/components/ui/button";
import { ArrowLeft } from "lucide-react";

export default function NewListingPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link href="/listings">
          <Button variant="ghost" size="sm">
            <ArrowLeft className="mr-2 h-4 w-4" />
            Back to Studio
          </Button>
        </Link>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Create Listing Content
          </h1>
          <p className="text-sm text-muted-foreground">
            Enter property details to generate 8 types of marketing content.
          </p>
        </div>
      </div>
      <ListingForm />
    </div>
  );
}
