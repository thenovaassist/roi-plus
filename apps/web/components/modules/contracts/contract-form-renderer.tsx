"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { Textarea } from "@/components/ui/textarea";
import { ChevronDown, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface TemplateField {
  id: string;
  label: string;
  type:
    | "text"
    | "textarea"
    | "number"
    | "date"
    | "select"
    | "checkbox"
    | "radio"
    | "currency"
    | "phone"
    | "address";
  required: boolean;
  placeholder?: string;
  options?: { value: string; label: string }[];
  default_value?: unknown;
  width?: "full" | "half" | "third" | "sixth";
  help_text?: string;
  auto_fill_from?: string;
}

interface TemplateSection {
  id: string;
  title: string;
  fields: TemplateField[];
}

interface ContractTemplate {
  id: string;
  title: string;
  trec_number: string | null;
  category: string;
  version: string;
  sections: TemplateSection[] | unknown;
  default_values: Record<string, unknown> | unknown;
  auto_attach_rules: unknown[] | unknown;
  is_active: boolean;
}

interface ContractFormRendererProps {
  template: ContractTemplate;
  values: Record<string, unknown>;
  onChange: (fieldId: string, value: unknown) => void;
  readOnly?: boolean;
}

const widthClasses: Record<string, string> = {
  full: "col-span-12",
  half: "col-span-12 sm:col-span-6",
  third: "col-span-12 sm:col-span-4",
  sixth: "col-span-12 sm:col-span-2",
};

function FieldRenderer({
  field,
  value,
  onChange,
  readOnly,
}: {
  field: TemplateField;
  value: unknown;
  onChange: (value: unknown) => void;
  readOnly?: boolean;
}) {
  const stringVal = value != null ? String(value) : "";
  const id = `field-${field.id}`;

  switch (field.type) {
    case "text":
    case "phone":
    case "address":
      return (
        <Input
          id={id}
          type={field.type === "phone" ? "tel" : "text"}
          value={stringVal}
          placeholder={field.placeholder}
          onChange={(e) => onChange(e.target.value)}
          readOnly={readOnly}
          className={readOnly ? "bg-muted/50" : ""}
        />
      );

    case "textarea":
      return (
        <Textarea
          id={id}
          value={stringVal}
          placeholder={field.placeholder}
          onChange={(e) => onChange(e.target.value)}
          readOnly={readOnly}
          rows={3}
          className={readOnly ? "bg-muted/50" : ""}
        />
      );

    case "number":
      return (
        <Input
          id={id}
          type="number"
          value={stringVal}
          placeholder={field.placeholder}
          onChange={(e) => onChange(e.target.valueAsNumber || "")}
          readOnly={readOnly}
          className={readOnly ? "bg-muted/50" : ""}
        />
      );

    case "date":
      return (
        <Input
          id={id}
          type="date"
          value={stringVal}
          onChange={(e) => onChange(e.target.value)}
          readOnly={readOnly}
          className={readOnly ? "bg-muted/50" : ""}
        />
      );

    case "currency":
      return (
        <div className="relative">
          <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">
            $
          </span>
          <Input
            id={id}
            type="number"
            value={stringVal}
            placeholder={field.placeholder ?? "0.00"}
            onChange={(e) => onChange(e.target.valueAsNumber || "")}
            readOnly={readOnly}
            className={cn("pl-7", readOnly && "bg-muted/50")}
          />
        </div>
      );

    case "select":
      return (
        <select
          id={id}
          value={stringVal}
          onChange={(e) => onChange(e.target.value)}
          disabled={readOnly}
          className={cn(
            "flex h-8 w-full items-center rounded-lg border border-input bg-transparent px-2.5 text-sm transition-colors outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50",
            readOnly && "bg-muted/50"
          )}
        >
          <option value="">Select...</option>
          {field.options?.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      );

    case "checkbox":
      return (
        <div className="flex items-center gap-2 pt-1">
          <Checkbox
            checked={!!value}
            onCheckedChange={(checked) => onChange(checked)}
            disabled={readOnly}
          />
          <span className="text-sm">{field.label}</span>
        </div>
      );

    case "radio":
      return (
        <div className="flex flex-wrap gap-4 pt-1">
          {field.options?.map((opt) => (
            <label
              key={opt.value}
              className="flex items-center gap-2 text-sm cursor-pointer"
            >
              <input
                type="radio"
                name={field.id}
                value={opt.value}
                checked={stringVal === opt.value}
                onChange={() => onChange(opt.value)}
                disabled={readOnly}
                className="h-4 w-4 accent-primary"
              />
              {opt.label}
            </label>
          ))}
        </div>
      );

    default:
      return (
        <Input
          id={id}
          value={stringVal}
          placeholder={field.placeholder}
          onChange={(e) => onChange(e.target.value)}
          readOnly={readOnly}
          className={readOnly ? "bg-muted/50" : ""}
        />
      );
  }
}

function SectionCard({
  section,
  values,
  onChange,
  readOnly,
}: {
  section: TemplateSection;
  values: Record<string, unknown>;
  onChange: (fieldId: string, value: unknown) => void;
  readOnly?: boolean;
}) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <Card>
      <CardHeader
        className="cursor-pointer select-none"
        onClick={() => setCollapsed(!collapsed)}
      >
        <CardTitle className="flex items-center gap-2 text-sm">
          {collapsed ? (
            <ChevronRight className="h-4 w-4 text-muted-foreground" />
          ) : (
            <ChevronDown className="h-4 w-4 text-muted-foreground" />
          )}
          {section.title}
        </CardTitle>
      </CardHeader>
      {!collapsed && (
        <CardContent>
          <div className="grid grid-cols-12 gap-x-4 gap-y-4">
            {section.fields.map((field) => {
              const colClass = widthClasses[field.width ?? "full"];
              if (field.type === "checkbox") {
                return (
                  <div key={field.id} className={colClass}>
                    <FieldRenderer
                      field={field}
                      value={values[field.id]}
                      onChange={(v) => onChange(field.id, v)}
                      readOnly={readOnly}
                    />
                    {field.help_text && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        {field.help_text}
                      </p>
                    )}
                  </div>
                );
              }
              return (
                <div key={field.id} className={cn(colClass, "space-y-1.5")}>
                  <Label htmlFor={`field-${field.id}`} className="text-xs">
                    {field.label}
                    {field.required && (
                      <span className="ml-0.5 text-destructive">*</span>
                    )}
                  </Label>
                  <FieldRenderer
                    field={field}
                    value={values[field.id]}
                    onChange={(v) => onChange(field.id, v)}
                    readOnly={readOnly}
                  />
                  {field.help_text && (
                    <p className="text-xs text-muted-foreground">
                      {field.help_text}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </CardContent>
      )}
    </Card>
  );
}

export function ContractFormRenderer({
  template,
  values,
  onChange,
  readOnly = false,
}: ContractFormRendererProps) {
  const sections: TemplateSection[] =
    typeof template.sections === "string"
      ? JSON.parse(template.sections)
      : template.sections ?? [];

  return (
    <div className="space-y-4">
      {sections.map((section) => (
        <SectionCard
          key={section.id}
          section={section}
          values={values}
          onChange={onChange}
          readOnly={readOnly}
        />
      ))}
    </div>
  );
}
