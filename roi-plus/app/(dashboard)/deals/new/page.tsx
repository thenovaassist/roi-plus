import { DealForm } from "@/components/modules/deals/deal-form";

export default function NewDealPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">New Deal</h1>
        <p className="text-sm text-muted-foreground">
          Create a new transaction to track.
        </p>
      </div>
      <DealForm />
    </div>
  );
}
