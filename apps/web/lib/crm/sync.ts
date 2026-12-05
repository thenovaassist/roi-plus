import { createServiceRoleClient } from "@/lib/supabase/server";
import type { CRMAdapter, CRMContact } from "@/lib/crm/interface";
import { FUBAdapter } from "@/lib/crm/adapters/fub";

export async function syncCRM(
  integrationId: string,
  organizationId: string
): Promise<{ created: number; updated: number; errors: number }> {
  const supabase = createServiceRoleClient();

  // Get integration credentials
  const { data: integration } = await supabase
    .from("integrations")
    .select("provider, credentials, last_sync_at")
    .eq("id", integrationId)
    .single();

  if (!integration) throw new Error("Integration not found");

  const creds = integration.credentials as Record<string, string>;
  let adapter: CRMAdapter;

  switch (integration.provider) {
    case "fub":
      adapter = new FUBAdapter(creds.api_key);
      break;
    default:
      throw new Error(`Unsupported CRM: ${integration.provider}`);
  }

  // Update status to syncing
  await supabase.from("integrations").update({ status: "syncing" } as any).eq("id", integrationId);

  let created = 0;
  let updated = 0;
  let errors = 0;

  try {
    const since = integration.last_sync_at ? new Date(integration.last_sync_at) : undefined;
    const crmContacts = await adapter.fetchContacts(since);

    for (const crmContact of crmContacts) {
      try {
        // Check if contact already exists by external_crm_id
        const { data: existing } = await supabase
          .from("contacts")
          .select("id")
          .eq("organization_id", organizationId)
          .eq("external_crm_id", crmContact.external_id)
          .eq("external_crm_source", integration.provider)
          .single();

        if (existing) {
          await supabase.from("contacts").update({
            first_name: crmContact.first_name,
            last_name: crmContact.last_name,
            email: crmContact.email,
            phone: crmContact.phone,
            tags: crmContact.tags,
          } as any).eq("id", existing.id);
          updated++;
        } else {
          await supabase.from("contacts").insert({
            organization_id: organizationId,
            first_name: crmContact.first_name,
            last_name: crmContact.last_name,
            email: crmContact.email,
            phone: crmContact.phone,
            tags: crmContact.tags,
            source: (crmContact.source as any) ?? "other",
            type: "lead",
            stage: "new",
            external_crm_id: crmContact.external_id,
            external_crm_source: integration.provider,
          } as any);
          created++;
        }
      } catch {
        errors++;
      }
    }

    // Update integration status
    await supabase.from("integrations").update({
      status: "connected",
      last_sync_at: new Date().toISOString(),
      sync_health: errors > 0 ? "degraded" : "healthy",
    } as any).eq("id", integrationId);

    // Log sync
    await supabase.from("sync_log").insert({
      integration_id: integrationId,
      direction: "inbound",
      entity_type: "contact",
      records_processed: crmContacts.length,
      records_created: created,
      records_updated: updated,
      errors,
      completed_at: new Date().toISOString(),
    } as any);

  } catch (error) {
    await supabase.from("integrations").update({
      status: "error",
      error_detail: error instanceof Error ? error.message : "Sync failed",
    } as any).eq("id", integrationId);
    throw error;
  }

  return { created, updated, errors };
}
