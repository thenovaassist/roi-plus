"use client";

import { useContractTemplates } from "@/hooks/use-contracts";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { FileText } from "lucide-react";

interface TemplateSelectorProps {
  onSelect: (templateId: string) => void;
}

const categoryColors: Record<string, string> = {
  contract: "bg-primary/10 text-primary",
  addendum: "bg-amber-500/10 text-amber-600",
  notice: "bg-blue-500/10 text-blue-600",
};

export function TemplateSelector({ onSelect }: TemplateSelectorProps) {
  const { data: templates, isLoading, error } = useContractTemplates();

  if (isLoading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-28 w-full rounded-xl" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-4 text-sm text-destructive">
        Failed to load templates: {error.message}
      </div>
    );
  }

  if (!templates || templates.length === 0) {
    return (
      <div className="flex min-h-[300px] flex-col items-center justify-center rounded-lg border border-dashed">
        <FileText className="mb-3 h-10 w-10 text-muted-foreground/30" />
        <p className="text-sm font-medium text-muted-foreground">
          No templates available
        </p>
      </div>
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {templates.map((tpl: any) => (
        <Card
          key={tpl.id}
          className="cursor-pointer transition-shadow hover:ring-2 hover:ring-primary/20"
          onClick={() => onSelect(tpl.id)}
        >
          <CardHeader>
            <div className="flex items-start justify-between gap-2">
              <CardTitle className="text-sm leading-snug">
                {tpl.title}
              </CardTitle>
              <Badge
                variant="secondary"
                className={categoryColors[tpl.category] ?? ""}
              >
                {tpl.category}
              </Badge>
            </div>
          </CardHeader>
          <CardContent>
            {tpl.trec_number && (
              <p className="text-xs text-muted-foreground">
                TREC {tpl.trec_number}
              </p>
            )}
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
