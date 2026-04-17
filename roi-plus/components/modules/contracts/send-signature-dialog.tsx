"use client";

import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { useSendForSignature } from "@/hooks/use-contracts";
import { Plus, Trash2, Send } from "lucide-react";

interface Signer {
  name: string;
  email: string;
  role: string;
}

interface SendSignatureDialogProps {
  contractId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function SendSignatureDialog({
  contractId,
  open,
  onOpenChange,
}: SendSignatureDialogProps) {
  const [buyer, setBuyer] = useState<Signer>({
    name: "",
    email: "",
    role: "buyer",
  });
  const [seller, setSeller] = useState<Signer>({
    name: "",
    email: "",
    role: "seller",
  });
  const [additional, setAdditional] = useState<Signer[]>([]);

  const mutation = useSendForSignature();

  const addSigner = () => {
    setAdditional((prev) => [
      ...prev,
      { name: "", email: "", role: "other" },
    ]);
  };

  const removeSigner = (idx: number) => {
    setAdditional((prev) => prev.filter((_, i) => i !== idx));
  };

  const updateAdditional = (
    idx: number,
    field: keyof Signer,
    value: string
  ) => {
    setAdditional((prev) =>
      prev.map((s, i) => (i === idx ? { ...s, [field]: value } : s))
    );
  };

  const canSend =
    buyer.name.trim() &&
    buyer.email.trim() &&
    seller.name.trim() &&
    seller.email.trim() &&
    !mutation.isPending;

  const handleSend = () => {
    const signers = [buyer, seller, ...additional].filter(
      (s) => s.name.trim() && s.email.trim()
    );
    mutation.mutate(
      { contractId, signers },
      { onSuccess: () => onOpenChange(false) }
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Send for Signature</DialogTitle>
          <DialogDescription>
            Add signers to send this contract for e-signature.
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-5 py-2">
          {/* Buyer */}
          <div className="space-y-3">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Buyer
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label className="text-xs">
                  Name <span className="text-destructive">*</span>
                </Label>
                <Input
                  value={buyer.name}
                  onChange={(e) =>
                    setBuyer((p) => ({ ...p, name: e.target.value }))
                  }
                  placeholder="Full name"
                />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">
                  Email <span className="text-destructive">*</span>
                </Label>
                <Input
                  type="email"
                  value={buyer.email}
                  onChange={(e) =>
                    setBuyer((p) => ({ ...p, email: e.target.value }))
                  }
                  placeholder="email@example.com"
                />
              </div>
            </div>
          </div>

          {/* Seller */}
          <div className="space-y-3">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Seller
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label className="text-xs">
                  Name <span className="text-destructive">*</span>
                </Label>
                <Input
                  value={seller.name}
                  onChange={(e) =>
                    setSeller((p) => ({ ...p, name: e.target.value }))
                  }
                  placeholder="Full name"
                />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs">
                  Email <span className="text-destructive">*</span>
                </Label>
                <Input
                  type="email"
                  value={seller.email}
                  onChange={(e) =>
                    setSeller((p) => ({ ...p, email: e.target.value }))
                  }
                  placeholder="email@example.com"
                />
              </div>
            </div>
          </div>

          {/* Additional signers */}
          {additional.map((signer, idx) => (
            <div key={idx} className="space-y-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Additional Signer {idx + 1}
                </p>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  onClick={() => removeSigner(idx)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-1.5">
                  <Label className="text-xs">Name</Label>
                  <Input
                    value={signer.name}
                    onChange={(e) =>
                      updateAdditional(idx, "name", e.target.value)
                    }
                    placeholder="Full name"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label className="text-xs">Email</Label>
                  <Input
                    type="email"
                    value={signer.email}
                    onChange={(e) =>
                      updateAdditional(idx, "email", e.target.value)
                    }
                    placeholder="email@example.com"
                  />
                </div>
              </div>
            </div>
          ))}

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={addSigner}
            className="w-full"
          >
            <Plus className="mr-2 h-3.5 w-3.5" />
            Add Signer
          </Button>
        </div>

        <DialogFooter>
          <Button onClick={handleSend} disabled={!canSend}>
            <Send className="mr-2 h-4 w-4" />
            {mutation.isPending ? "Sending..." : "Send for Signature"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
