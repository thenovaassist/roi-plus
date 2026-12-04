"use client";

import { use, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  useContractDocument,
} from "@/hooks/use-contracts";
import { fetchContractTemplate } from "@/lib/contracts/queries";
import { ContractFormRenderer } from "@/components/modules/contracts/contract-form-renderer";
import { SignatureStatus } from "@/components/modules/contracts/signature-status";
import { SendSignatureDialog } from "@/components/modules/contracts/send-signature-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ArrowLeft, Pencil, Send, CheckCircle2 } from "lucide-react";
import { cn } from "@/lib/utils";

const statusConfig: Record<string, { label: string; className: string }> = {
  draft: { label: "Draft", className: "bg-muted text-muted-foreground" },
  sent: { label: "Sent", className: "bg-blue-500/10 text-blue-600" },
  partially_signed: {
    label: "Partially Signed",
    className: "bg-amber-500/10 text-amber-600",
  },
  executed: {
    label: "Executed",
    className: "bg-emerald-500/10 text-emerald-600",
  },
  cancelled: {
    label: "Cancelled",
    className: "bg-destructive/10 text-destructive",
  },
  expired: { label: "Expired", className: "bg-muted text-muted-foreground" },
};

export default function ContractDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const { data: doc, isLoading, error } = useContractDocument(id);
  const [sendDialogOpen, setSendDialogOpen] = useState(false);

  const { data: template } = useQuery({
    queryKey: ["contract-template", doc?.template_id],
    queryFn: () => fetchContractTemplate(doc!.template_id),
    enabled: !!doc?.template_id,
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-16 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    );
  }

  if (error || !doc) {
    return (
      <div className="space-y-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => router.push("/contracts")}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back to Contracts
        </Button>
        <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
          {error?.message ?? "Contract not found"}
        </div>
      </div>
    );
  }

  const status = statusConfig[doc.status] ?? statusConfig.draft;
  const fieldValues =
    typeof doc.field_values === "string"
      ? JSON.parse(doc.field_values)
      : doc.field_values ?? {};

  return (
    <div className="space-y-6">
      <Button
        variant="ghost"
        size="sm"
        onClick={() => router.push("/contracts")}
      >
        <ArrowLeft className="mr-2 h-4 w-4" />
        Back to Contracts
      </Button>

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight">
              {doc.title}
            </h1>
            <Badge variant="secondary" className={cn(status.className)}>
              {status.label}
            </Badge>
          </div>
          {template?.trec_number && (
            <p className="mt-1 text-xs text-muted-foreground">
              TREC {template.trec_number}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2">
          {doc.status === "draft" && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => router.push(`/contracts/new`)}
            >
              <Pencil className="mr-2 h-3.5 w-3.5" />
              Edit
            </Button>
          )}
          {(doc.status === "draft" || doc.status === "sent") && (
            <Button size="sm" onClick={() => setSendDialogOpen(true)}>
              <Send className="mr-2 h-3.5 w-3.5" />
              Send for Signature
            </Button>
          )}
        </div>
      </div>

      {/* Executed banner */}
      {doc.status === "executed" && (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
          <CheckCircle2 className="h-5 w-5 text-emerald-500" />
          <p className="text-sm font-medium text-emerald-600">
            Fully Executed
          </p>
        </div>
      )}

      {/* Contract form read-only */}
      {template && (
        <ContractFormRenderer
          template={template}
          values={fieldValues}
          onChange={() => {}}
          readOnly
        />
      )}

      {/* Signature status */}
      <SignatureStatus contractId={id} />

      {/* Send dialog */}
      <SendSignatureDialog
        contractId={id}
        open={sendDialogOpen}
        onOpenChange={setSendDialogOpen}
      />
    </div>
  );
}
