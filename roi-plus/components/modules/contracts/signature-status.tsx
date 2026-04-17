"use client";

import { useContractSignatures } from "@/hooks/use-contracts";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Copy, Check } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";

const statusDisplay: Record<
  string,
  { icon: string; label: string; className: string }
> = {
  pending: {
    icon: "\u23f3",
    label: "Pending",
    className: "bg-muted text-muted-foreground",
  },
  viewed: {
    icon: "\ud83d\udc41",
    label: "Viewed",
    className: "bg-blue-500/10 text-blue-600",
  },
  signed: {
    icon: "\u2705",
    label: "Signed",
    className: "bg-emerald-500/10 text-emerald-600",
  },
  expired: {
    icon: "\u274c",
    label: "Expired",
    className: "bg-destructive/10 text-destructive",
  },
};

const roleColors: Record<string, string> = {
  buyer: "bg-blue-500/10 text-blue-600",
  seller: "bg-purple-500/10 text-purple-600",
  buyer_agent: "bg-blue-500/10 text-blue-600",
  seller_agent: "bg-purple-500/10 text-purple-600",
  other: "bg-muted text-muted-foreground",
};

function CopyLink({ token }: { token: string }) {
  const [copied, setCopied] = useState(false);
  const url = `${typeof window !== "undefined" ? window.location.origin : ""}/sign/${token}`;

  const copy = async () => {
    await navigator.clipboard.writeText(url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon-sm"
      onClick={copy}
      title="Copy signing link"
    >
      {copied ? (
        <Check className="h-3.5 w-3.5 text-emerald-500" />
      ) : (
        <Copy className="h-3.5 w-3.5" />
      )}
    </Button>
  );
}

export function SignatureStatus({ contractId }: { contractId: string }) {
  const { data: signatures, isLoading } =
    useContractSignatures(contractId);

  if (isLoading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Signatures</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {Array.from({ length: 2 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </CardContent>
      </Card>
    );
  }

  if (!signatures || signatures.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Signatures</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">
            No signers assigned yet.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-sm">Signatures</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {signatures.map((sig: any) => {
          const display =
            statusDisplay[sig.status] ?? statusDisplay.pending;
          return (
            <div
              key={sig.id}
              className="flex items-center justify-between rounded-lg border p-3"
            >
              <div className="flex items-center gap-3">
                <div>
                  <p className="text-sm font-medium">{sig.signer_name}</p>
                  <p className="text-xs text-muted-foreground">
                    {sig.signer_email}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge
                  variant="secondary"
                  className={cn(roleColors[sig.signer_role] ?? "")}
                >
                  {sig.signer_role}
                </Badge>
                <Badge variant="secondary" className={cn(display.className)}>
                  {display.icon} {display.label}
                </Badge>
                {sig.status !== "signed" && sig.signing_token && (
                  <CopyLink token={sig.signing_token} />
                )}
              </div>
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
