"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { useAuth } from "@/components/providers/auth-provider";
import { useUser } from "@/hooks/use-user";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";

const ROI_FIELDS = [
  { key: "first_name", label: "First Name", required: true },
  { key: "last_name", label: "Last Name", required: false },
  { key: "email", label: "Email", required: false },
  { key: "phone", label: "Phone", required: false },
  { key: "type", label: "Type", required: false },
  { key: "source", label: "Source", required: false },
  { key: "stage", label: "Stage", required: false },
  { key: "tags", label: "Tags", required: false },
  { key: "_skip", label: "\u2014 Skip Column \u2014", required: false },
];

interface CsvPreviewProps {
  data: { headers: string[]; rows: string[][]; fileName: string };
  onCancel: () => void;
  onImportComplete: () => void;
}

export function CsvPreview({ data, onCancel, onImportComplete }: CsvPreviewProps) {
  const { user } = useAuth();
  const { data: profile } = useUser();
  const queryClient = useQueryClient();
  const [importing, setImporting] = useState(false);

  // Auto-guess column mappings
  const [mappings, setMappings] = useState<Record<number, string>>(() => {
    const guesses: Record<number, string> = {};
    data.headers.forEach((header, i) => {
      const h = header.toLowerCase().replace(/[^a-z]/g, "");
      if (h.includes("first") || h === "firstname") guesses[i] = "first_name";
      else if (h.includes("last") || h === "lastname") guesses[i] = "last_name";
      else if (h.includes("email")) guesses[i] = "email";
      else if (h.includes("phone") || h.includes("mobile") || h.includes("cell")) guesses[i] = "phone";
      else if (h.includes("type")) guesses[i] = "type";
      else if (h.includes("source") || h.includes("origin")) guesses[i] = "source";
      else if (h.includes("stage") || h.includes("status")) guesses[i] = "stage";
      else if (h.includes("tag")) guesses[i] = "tags";
      else guesses[i] = "_skip";
    });
    return guesses;
  });

  const hasFirstName = Object.values(mappings).includes("first_name");

  async function handleImport() {
    if (!user?.id || !profile?.organization_id) {
      toast.error("Not authenticated");
      return;
    }

    if (!hasFirstName) {
      toast.error("Map at least one column to First Name");
      return;
    }

    setImporting(true);

    // Build contact objects from mapped columns
    const contacts = data.rows.map((row) => {
      const contact: Record<string, string> = {};
      Object.entries(mappings).forEach(([colIndex, field]) => {
        if (field !== "_skip") {
          contact[field] = row[Number(colIndex)]?.trim() ?? "";
        }
      });
      return contact;
    }).filter((c) => c.first_name); // Skip rows with no first name

    try {
      const res = await fetch("/api/contacts/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ contacts }),
      });

      if (!res.ok) {
        const body = await res.json();
        throw new Error(body.error ?? "Import failed");
      }

      const result = await res.json();
      queryClient.invalidateQueries({ queryKey: ["contacts"] });
      toast.success(`Imported ${result.created} contacts. ${result.skipped} duplicates skipped.`);
      onImportComplete();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Import failed");
    } finally {
      setImporting(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium">{data.fileName}</p>
          <p className="text-xs text-muted-foreground">{data.rows.length} rows found</p>
        </div>
        <Badge variant="outline">{data.headers.length} columns</Badge>
      </div>

      {/* Column mapping */}
      <div className="space-y-2">
        <Label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Map Columns
        </Label>
        <div className="space-y-1.5">
          {data.headers.map((header, i) => (
            <div key={i} className="flex items-center gap-3">
              <span className="w-40 truncate text-xs text-muted-foreground">{header}</span>
              <span className="text-xs text-muted-foreground">{"\u2192"}</span>
              <select
                value={mappings[i] ?? "_skip"}
                onChange={(e) => setMappings((prev) => ({ ...prev, [i]: e.target.value }))}
                className="flex-1 rounded-md border bg-background px-2 py-1 text-xs"
              >
                {ROI_FIELDS.map((f) => (
                  <option key={f.key} value={f.key}>{f.label}</option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Preview first 5 rows */}
      <div>
        <Label className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Preview (first 5 rows)
        </Label>
        <div className="mt-1 overflow-x-auto rounded border">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b bg-muted/30">
                {data.headers.map((h, i) => (
                  <th key={i} className="px-2 py-1.5 text-left font-medium">
                    {mappings[i] !== "_skip" ? ROI_FIELDS.find((f) => f.key === mappings[i])?.label ?? h : <span className="text-muted-foreground/50">Skipped</span>}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.rows.slice(0, 5).map((row, i) => (
                <tr key={i} className="border-b">
                  {row.map((cell, j) => (
                    <td key={j} className={`px-2 py-1 ${mappings[j] === "_skip" ? "text-muted-foreground/30" : ""}`}>
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Actions */}
      <div className="flex justify-between">
        <Button variant="outline" size="sm" onClick={onCancel}>
          Cancel
        </Button>
        <Button size="sm" onClick={handleImport} disabled={importing || !hasFirstName}>
          {importing ? (
            <>
              <Loader2 className="mr-2 h-3 w-3 animate-spin" />
              Importing...
            </>
          ) : (
            `Import ${data.rows.length} Contacts`
          )}
        </Button>
      </div>
    </div>
  );
}
