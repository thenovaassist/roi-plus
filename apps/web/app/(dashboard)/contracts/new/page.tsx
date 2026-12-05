"use client";

import { useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { TemplateSelector } from "@/components/modules/contracts/template-selector";
import { ContractFormRenderer } from "@/components/modules/contracts/contract-form-renderer";
import { useCreateContract } from "@/hooks/use-contracts";
import { fetchContractTemplate } from "@/lib/contracts/queries";
import { Button } from "@/components/ui/button";
import { ArrowLeft, Save, Eye } from "lucide-react";

export default function NewContractPage() {
  const router = useRouter();
  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(
    null
  );
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [title, setTitle] = useState("");

  const { data: template } = useQuery({
    queryKey: ["contract-template", selectedTemplateId],
    queryFn: () => fetchContractTemplate(selectedTemplateId!),
    enabled: !!selectedTemplateId,
  });

  const createMutation = useCreateContract();

  const handleFieldChange = useCallback(
    (fieldId: string, value: unknown) => {
      setValues((prev) => ({ ...prev, [fieldId]: value }));
    },
    []
  );

  const handleSelectTemplate = useCallback((id: string) => {
    setSelectedTemplateId(id);
    setValues({});
  }, []);

  const handleSaveDraft = useCallback(async () => {
    if (!selectedTemplateId || !template) return;
    const contractTitle = title.trim() || template.title;
    createMutation.mutate(
      {
        template_id: selectedTemplateId,
        title: contractTitle,
        field_values: values,
      },
      {
        onSuccess: () => router.push("/contracts"),
      }
    );
  }, [selectedTemplateId, template, title, values, createMutation, router]);

  const handleReview = useCallback(async () => {
    if (!selectedTemplateId || !template) return;
    const contractTitle = title.trim() || template.title;
    createMutation.mutate(
      {
        template_id: selectedTemplateId,
        title: contractTitle,
        field_values: values,
      },
      {
        onSuccess: (data: any) => router.push(`/contracts/${data.id}`),
      }
    );
  }, [selectedTemplateId, template, title, values, createMutation, router]);

  // Step 1: Template selection
  if (!selectedTemplateId || !template) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            New Contract
          </h1>
          <p className="text-sm text-muted-foreground">
            Select a TREC form template to get started.
          </p>
        </div>
        <TemplateSelector onSelect={handleSelectTemplate} />
      </div>
    );
  }

  // Step 2: Fill in the form
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setSelectedTemplateId(null)}
        >
          <ArrowLeft className="mr-2 h-4 w-4" />
          Back
        </Button>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {template.title}
          </h1>
          {template.trec_number && (
            <p className="text-xs text-muted-foreground">
              TREC {template.trec_number}
            </p>
          )}
        </div>
      </div>

      <div className="space-y-2">
        <label className="text-xs font-medium text-muted-foreground">
          Contract Title
        </label>
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder={template.title}
          className="flex h-8 w-full max-w-md rounded-lg border border-input bg-transparent px-2.5 text-sm transition-colors outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
        />
      </div>

      <ContractFormRenderer
        template={template}
        values={values}
        onChange={handleFieldChange}
      />

      <div className="flex items-center gap-3 border-t pt-4">
        <Button
          variant="outline"
          onClick={handleSaveDraft}
          disabled={createMutation.isPending}
        >
          <Save className="mr-2 h-4 w-4" />
          Save Draft
        </Button>
        <Button
          onClick={handleReview}
          disabled={createMutation.isPending}
        >
          <Eye className="mr-2 h-4 w-4" />
          Review
        </Button>
      </div>
    </div>
  );
}
