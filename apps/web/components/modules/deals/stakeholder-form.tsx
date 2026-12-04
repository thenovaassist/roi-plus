"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { useCreateStakeholder } from "@/hooks/use-deal";
import { stakeholderRoleEnum } from "@/lib/deals/schemas";
import { Plus } from "lucide-react";

interface StakeholderFormProps {
  dealId: string;
}

const roleLabels: Record<string, string> = {
  buyer: "Buyer",
  seller: "Seller",
  buyer_agent: "Buyer's Agent",
  seller_agent: "Seller's Agent",
  lender: "Lender",
  title: "Title Company",
  inspector: "Inspector",
  appraiser: "Appraiser",
  attorney: "Attorney",
  other: "Other",
};

export function StakeholderForm({ dealId }: StakeholderFormProps) {
  const [open, setOpen] = useState(false);
  const [role, setRole] = useState<string>("lender");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [company, setCompany] = useState("");
  const createStakeholder = useCreateStakeholder(dealId);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!name.trim()) return;

    const parsed = stakeholderRoleEnum.safeParse(role);
    if (!parsed.success) return;

    createStakeholder.mutate(
      {
        role: parsed.data,
        name: name.trim(),
        email: email || undefined,
        phone: phone || undefined,
        company: company || undefined,
      },
      {
        onSuccess: () => {
          setOpen(false);
          setName("");
          setEmail("");
          setPhone("");
          setCompany("");
        },
      }
    );
  }

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        render={<Button variant="outline" size="sm" className="gap-1" />}
      >
        <Plus className="h-3.5 w-3.5" />
        Add
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add Stakeholder</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label>Role *</Label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-md border bg-background px-3 py-2 text-sm"
            >
              {Object.entries(roleLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label>Name *</Label>
            <Input
              placeholder="John Smith"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-2">
              <Label>Email</Label>
              <Input
                type="email"
                placeholder="john@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label>Phone</Label>
              <Input
                placeholder="(915) 555-0123"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label>Company</Label>
            <Input
              placeholder="ABC Lending"
              value={company}
              onChange={(e) => setCompany(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={createStakeholder.isPending}>
              {createStakeholder.isPending ? "Adding..." : "Add Stakeholder"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
