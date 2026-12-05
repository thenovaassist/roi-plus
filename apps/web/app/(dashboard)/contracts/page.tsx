import Link from "next/link";
import { ContractList } from "@/components/modules/contracts/contract-list";
import { Button } from "@/components/ui/button";
import { Plus } from "lucide-react";

export default function ContractsPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Contracts</h1>
          <p className="text-sm text-muted-foreground">
            Create, sign, and manage TREC contracts.
          </p>
        </div>
        <Link href="/contracts/new">
          <Button>
            <Plus className="mr-2 h-4 w-4" />
            New Contract
          </Button>
        </Link>
      </div>
      <ContractList />
    </div>
  );
}
