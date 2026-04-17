import { createServiceRoleClient } from "@/lib/supabase/server";
import { SigningView } from "@/components/modules/contracts/signing-view";

export default async function SigningPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const supabase = createServiceRoleClient();

  // Fetch signature request by token
  const { data: signature, error } = await supabase
    .from("contract_signatures")
    .select("*, contract:contract_documents(*)")
    .eq("signing_token", token)
    .single();

  if (error || !signature) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-4">
        <div className="max-w-sm text-center">
          <h1 className="text-xl font-semibold">Invalid Link</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This signing link is invalid or has been removed.
          </p>
        </div>
      </div>
    );
  }

  // Check if token is expired
  const isExpired = new Date(signature.token_expires_at) < new Date();
  if (isExpired) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-4">
        <div className="max-w-sm text-center">
          <h1 className="text-xl font-semibold">Link Expired</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This signing link has expired. Please contact your agent for a new
            link.
          </p>
        </div>
      </div>
    );
  }

  // Check if already signed
  if (signature.status === "signed") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-4">
        <div className="max-w-sm text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500/10">
            <svg
              className="h-7 w-7 text-emerald-500"
              fill="none"
              stroke="currentColor"
              strokeWidth={2}
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M5 13l4 4L19 7"
              />
            </svg>
          </div>
          <h1 className="text-xl font-semibold">Already Signed</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            This document has already been signed by {signature.signer_name} on{" "}
            {new Date(signature.signed_at!).toLocaleDateString()}.
          </p>
        </div>
      </div>
    );
  }

  // Fetch the template for the contract
  const contract = signature.contract as any;
  const { data: template } = await supabase
    .from("contract_templates")
    .select("*")
    .eq("id", contract.template_id)
    .single();

  if (!template) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-4">
        <div className="max-w-sm text-center">
          <h1 className="text-xl font-semibold">Error</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            Could not load the contract template.
          </p>
        </div>
      </div>
    );
  }

  const fieldValues =
    typeof contract.field_values === "string"
      ? JSON.parse(contract.field_values)
      : contract.field_values ?? {};

  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto max-w-3xl px-4 py-8">
        <SigningView
          token={token}
          signerName={signature.signer_name}
          signerRole={signature.signer_role}
          template={template}
          fieldValues={fieldValues}
        />
      </div>
    </div>
  );
}
