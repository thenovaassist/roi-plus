import { NextResponse } from "next/server";
import { createServerSupabaseClient, createServiceRoleClient } from "@/lib/supabase/server";

export async function POST(request: Request) {
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data: profile } = await supabase
    .from("users")
    .select("organization_id")
    .eq("id", user.id)
    .single();

  if (!profile?.organization_id) {
    return NextResponse.json({ error: "No organization" }, { status: 400 });
  }

  const { contacts } = await request.json();
  if (!Array.isArray(contacts) || contacts.length === 0) {
    return NextResponse.json({ error: "No contacts provided" }, { status: 400 });
  }

  const serviceClient = createServiceRoleClient();

  // Fetch existing contacts for dedup (by email and phone)
  const { data: existing } = await serviceClient
    .from("contacts")
    .select("email, phone")
    .eq("organization_id", profile.organization_id);

  const existingEmails = new Set((existing ?? []).map((c) => c.email?.toLowerCase()).filter(Boolean));
  const existingPhones = new Set((existing ?? []).map((c) => c.phone).filter(Boolean));

  let created = 0;
  let skipped = 0;

  // Process in batches of 50
  const batchSize = 50;
  for (let i = 0; i < contacts.length; i += batchSize) {
    const batch = contacts.slice(i, i + batchSize);
    const toInsert = [];

    for (const contact of batch) {
      // Dedup check
      const email = contact.email?.toLowerCase()?.trim();
      const phone = contact.phone?.trim();

      if ((email && existingEmails.has(email)) || (phone && existingPhones.has(phone))) {
        skipped++;
        continue;
      }

      toInsert.push({
        organization_id: profile.organization_id,
        first_name: contact.first_name?.trim() ?? "Unknown",
        last_name: contact.last_name?.trim() ?? null,
        email: email ?? null,
        phone: phone ?? null,
        type: contact.type ?? "lead",
        source: contact.source ?? "manual",
        stage: contact.stage ?? "new",
        tags: contact.tags ? contact.tags.split(",").map((t: string) => t.trim()) : [],
      });

      // Add to dedup sets
      if (email) existingEmails.add(email);
      if (phone) existingPhones.add(phone);
    }

    if (toInsert.length > 0) {
      const { error } = await serviceClient
        .from("contacts")
        .insert(toInsert as any);

      if (error) {
        console.error("Batch import error:", error);
      } else {
        created += toInsert.length;
      }
    }
  }

  return NextResponse.json({ created, skipped, total: contacts.length });
}
