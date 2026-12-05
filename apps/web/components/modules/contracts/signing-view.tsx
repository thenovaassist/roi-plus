"use client";

import { useState, useCallback } from "react";
import { SignaturePad } from "@/components/modules/contracts/signature-pad";
import { ContractFormRenderer } from "@/components/modules/contracts/contract-form-renderer";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckCircle2, Loader2 } from "lucide-react";

interface SigningViewProps {
  token: string;
  signerName: string;
  signerRole: string;
  template: any;
  fieldValues: Record<string, unknown>;
  agentName?: string;
  brokerageName?: string;
  agentLogoUrl?: string;
}

export function SigningView({
  token,
  signerName,
  signerRole,
  template,
  fieldValues,
  agentName,
  brokerageName,
  agentLogoUrl,
}: SigningViewProps) {
  const [signatureDataUrl, setSignatureDataUrl] = useState<string | null>(null);
  const [initialsDataUrl, setInitialsDataUrl] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [completed, setCompleted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const todayStr = new Date().toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
  });

  const canSubmit = !!signatureDataUrl && !submitting;

  const handleSubmit = useCallback(async () => {
    if (!signatureDataUrl) return;
    setSubmitting(true);
    setError(null);

    try {
      const res = await fetch("/api/contracts/sign", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          token,
          signature_data_url: signatureDataUrl,
          initials_data_url: initialsDataUrl,
        }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.error ?? "Failed to submit signature");
      }

      setCompleted(true);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  }, [token, signatureDataUrl, initialsDataUrl]);

  if (completed) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
        <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-emerald-500/10">
          <CheckCircle2 className="h-8 w-8 text-emerald-500" />
        </div>
        <h2 className="text-xl font-semibold">Signature Submitted</h2>
        <p className="mt-2 max-w-md text-sm text-muted-foreground">
          Thank you, {signerName}. Your signature has been recorded. You will
          receive a copy of the fully executed contract once all parties have
          signed.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 pb-12">
      {/* Agent branding */}
      <div className="flex items-center gap-4 rounded-xl border bg-card p-4">
        {agentLogoUrl && (
          <img
            src={agentLogoUrl}
            alt=""
            className="h-10 w-10 rounded-full object-cover"
          />
        )}
        <div>
          {agentName && (
            <p className="text-sm font-medium">{agentName}</p>
          )}
          {brokerageName && (
            <p className="text-xs text-muted-foreground">{brokerageName}</p>
          )}
        </div>
      </div>

      {/* Contract title */}
      <div>
        <h1 className="text-lg font-semibold">{template.title}</h1>
        {template.trec_number && (
          <p className="text-xs text-muted-foreground">
            TREC {template.trec_number}
          </p>
        )}
        <p className="mt-1 text-sm text-muted-foreground">
          Signing as: <span className="font-medium text-foreground">{signerName}</span>{" "}
          ({signerRole})
        </p>
      </div>

      {/* Contract body — read-only */}
      <ContractFormRenderer
        template={template}
        values={fieldValues}
        onChange={() => {}}
        readOnly
      />

      {/* Signing section */}
      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Sign Below</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <SignaturePad
            onSave={setSignatureDataUrl}
            label="Signature"
            width={500}
            height={180}
          />

          <SignaturePad
            onSave={setInitialsDataUrl}
            label="Initials"
            width={200}
            height={100}
          />

          <div className="space-y-1.5">
            <p className="text-xs font-medium text-muted-foreground">
              Date Signed
            </p>
            <p className="text-sm">{todayStr}</p>
          </div>

          {error && (
            <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-3 text-sm text-destructive">
              {error}
            </div>
          )}

          <Button
            onClick={handleSubmit}
            disabled={!canSubmit}
            className="w-full"
            size="lg"
          >
            {submitting ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                Submitting...
              </>
            ) : (
              "Sign & Submit"
            )}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
