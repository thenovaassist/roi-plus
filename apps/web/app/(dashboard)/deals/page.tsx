import Link from "next/link";
import { DealList } from "@/components/modules/deals/deal-list";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";

export default function DealsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Deals</h1>
          <p className="text-sm text-muted-foreground">
            Track every transaction from contract to close.
          </p>
        </div>
        <Link href="/deals/new">
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            New Deal
          </Button>
        </Link>
      </div>
      <DealList />
    </div>
  );
}
