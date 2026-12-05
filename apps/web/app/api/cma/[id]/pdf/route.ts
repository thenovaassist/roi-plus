import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

/** Download a CMA PDF. Row-level security limits it to the signed-in agent's own team. */
export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await createServerSupabaseClient();
  const { data: { user } } = await supabase.auth.getUser();
  if (!user) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  const { data, error } = await (supabase as unknown as { schema: (s: string) => { from: (t: string) => any } })
    .schema("workforce")
    .from("cma_reports")
    .select("pdf, pdf_name, status")
    .eq("id", id)
    .single();
  if (error || !data) return NextResponse.json({ error: "Not found" }, { status: 404 });
  if (data.status !== "ready" || !data.pdf) return NextResponse.json({ error: "Not ready yet" }, { status: 409 });

  // PostgREST returns bytea as a hex string ("\\x2550...")
  const hex = String(data.pdf).replace(/^\\x/, "");
  const bytes = Buffer.from(hex, "hex");
  const name = String(data.pdf_name ?? "CMA.pdf").replace(/[^A-Za-z0-9 ._-]/g, "");
  return new NextResponse(bytes, {
    headers: {
      "Content-Type": "application/pdf",
      "Content-Disposition": `inline; filename="${name}"`,
      "Cache-Control": "private, no-store",
    },
  });
}
