"use client";

import { useRouter } from "next/navigation";
import { ProspectForm } from "@/components/modules/prospects/prospect-form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ArrowLeft, Upload } from "lucide-react";
import { useState, useRef } from "react";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { bulkImportProspects } from "@/lib/prospects/actions";
import { toast } from "sonner";

export default function FindProspectsPage() {
  const router = useRouter();
  const { user } = useAuth();
  const { data: profile } = useUser();
  const [importing, setImporting] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  async function handleCSVImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !user?.id || !profile?.organization_id) return;

    setImporting(true);
    try {
      const Papa = (await import("papaparse")).default;
      const text = await file.text();

      const { data } = Papa.parse<Record<string, string>>(text, {
        header: true,
        skipEmptyLines: true,
      });

      const prospects = data
        .filter((row) => row.owner_first_name || row.owner_name)
        .map((row) => {
          const nameParts = (row.owner_name ?? "").split(" ");
          return {
            owner_first_name: row.owner_first_name ?? nameParts[0] ?? "Unknown",
            owner_last_name: row.owner_last_name ?? nameParts.slice(1).join(" ") ?? undefined,
            owner_phone: row.owner_phone ?? row.phone ?? undefined,
            owner_email: row.owner_email ?? row.email ?? undefined,
            property_address: row.property_address ?? row.address ?? "Unknown",
            city: row.city ?? undefined,
            state: row.state ?? undefined,
            zip: row.zip ?? undefined,
            estimated_value: row.estimated_value ? Number(row.estimated_value) : undefined,
            equity_percent: row.equity_percent ? Number(row.equity_percent) : undefined,
            source: "csv" as const,
            motivation_signals: row.motivation_signals ? row.motivation_signals.split(",").map((s: string) => s.trim()) : [],
          };
        });

      if (prospects.length === 0) {
        toast.error("No valid prospects found in CSV");
        return;
      }

      const result = await bulkImportProspects(prospects, user.id, profile.organization_id);
      toast.success(`Imported ${result.created} of ${result.total} prospects`);
      router.push("/prospects");
    } catch (err) {
      toast.error("Failed to import CSV");
      console.error(err);
    } finally {
      setImporting(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <Button variant="ghost" size="sm" onClick={() => router.push("/prospects")}>
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Find Prospects</h1>
          <p className="text-sm text-muted-foreground">
            Add prospects manually or import a CSV list.
          </p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Manual add */}
        <div>
          <ProspectForm />
        </div>

        {/* CSV import */}
        <div>
          <Card>
            <CardHeader>
              <CardTitle>Import from CSV</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-muted-foreground">
                Upload a CSV file with columns: owner_first_name, owner_last_name,
                property_address, city, state, zip, owner_phone, owner_email,
                estimated_value, equity_percent, motivation_signals.
              </p>
              <p className="text-xs text-muted-foreground">
                Alternatively use: owner_name (full name), address, phone, email.
              </p>
              <div className="space-y-2">
                <Label htmlFor="csv-file">CSV File</Label>
                <Input
                  ref={fileRef}
                  id="csv-file"
                  type="file"
                  accept=".csv"
                  onChange={handleCSVImport}
                  disabled={importing}
                />
              </div>
              {importing && (
                <p className="text-sm text-muted-foreground">Importing prospects...</p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
