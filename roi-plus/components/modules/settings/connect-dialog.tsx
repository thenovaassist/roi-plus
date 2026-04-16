"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useConnectIntegration } from "@/hooks/use-integrations";
import type { ProviderConfig } from "@/lib/integrations/providers";

interface ConnectDialogProps {
  provider: ProviderConfig | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function ConnectDialog({ provider, open, onOpenChange }: ConnectDialogProps) {
  const [values, setValues] = useState<Record<string, string>>({});
  const connectMutation = useConnectIntegration();

  if (!provider) return null;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();

    // Validate required fields
    for (const field of provider!.fields) {
      if (field.required && !values[field.key]?.trim()) {
        return;
      }
    }

    connectMutation.mutate(
      {
        provider: provider!.id,
        type: provider!.type,
        credentials: values,
      },
      {
        onSuccess: () => {
          onOpenChange(false);
          setValues({});
        },
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Connect {provider.name}</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          {provider.fields.map((field) => (
            <div key={field.key} className="space-y-2">
              <Label>{field.label} {field.required && "*"}</Label>
              <Input
                type={field.type}
                placeholder={field.placeholder}
                value={values[field.key] ?? ""}
                onChange={(e) => setValues((prev) => ({ ...prev, [field.key]: e.target.value }))}
                required={field.required}
              />
            </div>
          ))}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={connectMutation.isPending}>
              {connectMutation.isPending ? "Connecting..." : "Connect"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
