"use client";

import { useState, useCallback } from "react";
import Papa from "papaparse";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Upload, FileSpreadsheet } from "lucide-react";
import { CsvPreview } from "@/components/modules/settings/csv-preview";
import { toast } from "sonner";

interface ParsedData {
  headers: string[];
  rows: string[][];
  fileName: string;
}

export function CsvImport() {
  const [parsedData, setParsedData] = useState<ParsedData | null>(null);

  const handleFileUpload = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith(".csv") && !file.name.endsWith(".tsv") && !file.name.endsWith(".txt")) {
      toast.error("Please upload a CSV file");
      return;
    }

    Papa.parse(file, {
      complete: (result) => {
        if (result.data.length < 2) {
          toast.error("File is empty or has no data rows");
          return;
        }
        const headers = (result.data[0] as string[]).map((h) => h?.trim() ?? "");
        const rows = (result.data as string[][]).slice(1).filter((row) => row.some((cell) => cell?.trim()));
        setParsedData({ headers, rows, fileName: file.name });
      },
      error: (error) => {
        toast.error(`Failed to parse file: ${error.message}`);
      },
    });

    // Reset the input so the same file can be selected again
    e.target.value = "";
  }, []);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FileSpreadsheet className="h-5 w-5" />
          Import Contacts
        </CardTitle>
      </CardHeader>
      <CardContent>
        {!parsedData ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed p-8">
            <Upload className="mb-3 h-8 w-8 text-muted-foreground/40" />
            <p className="mb-1 text-sm font-medium">Upload a CSV file</p>
            <p className="mb-4 text-xs text-muted-foreground">
              Export contacts from any CRM and import them here.
            </p>
            <label className="cursor-pointer">
              <span className="inline-flex items-center justify-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground shadow hover:bg-primary/90">
                Choose File
              </span>
              <input
                type="file"
                accept=".csv,.tsv,.txt"
                className="hidden"
                onChange={handleFileUpload}
              />
            </label>
          </div>
        ) : (
          <CsvPreview
            data={parsedData}
            onCancel={() => setParsedData(null)}
            onImportComplete={() => setParsedData(null)}
          />
        )}
      </CardContent>
    </Card>
  );
}
