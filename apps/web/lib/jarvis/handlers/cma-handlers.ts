import type { ActionHandler, ActionContext } from "@/lib/jarvis/action-types";
import { registerAction } from "@/lib/jarvis/action-executor";

/**
 * On-the-fly CMAs: "I have a listing appointment at 123 Main St. Pull a CMA and absorption rate within a mile,
 * email it to me and to the Garcias."
 *
 * Jarvis files the request through workforce.request_cma() (the caller's own team only). A worker builds it from
 * the brokerage's licensed MLS copy, renders the agent's branded PDF, and emails it through Guardian and Courier.
 * Clients get it only because the agent named them; Guardian still blocks anyone who opted out.
 */

type Workforce = { schema: (s: string) => { from: (t: string) => any; rpc: (fn: string, args: Record<string, unknown>) => any } };
const wf = (context: ActionContext) => (context.supabase as unknown as Workforce).schema("workforce");

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const emails = (v: unknown): string[] =>
  (Array.isArray(v) ? v : String(v ?? "").split(/[,;\s]+/)).map((e) => String(e).trim()).filter((e) => EMAIL.test(e));
const num = (v: unknown) => {
  const n = Number(String(v ?? "").replace(/[^0-9.]/g, ""));
  return Number.isFinite(n) && n > 0 ? n : undefined;
};

const handlePrepareCma: ActionHandler = async (data, context) => {
  const address = String(data.property_address ?? data.address ?? "").trim();
  if (address.length < 5) return { success: false, message: "What's the property address?" };
  const clients = emails(data.client_emails);
  const specs: Record<string, number> = {};
  for (const k of ["beds", "baths", "sqft"]) {
    const v = num(data[k]);
    if (v) specs[k] = v;
  }
  const { data: id, error } = await wf(context).rpc("request_cma", {
    p_address: address,
    p_radius_miles: num(data.radius_miles) ?? null,
    p_specs: specs,
    p_email_me: data.email_me !== false,
    p_client_emails: clients,
  });
  if (error) return { success: false, message: `I couldn't start that CMA: ${error.message}` };
  const to = [data.email_me !== false ? "you" : null, clients.length ? clients.join(" and ") : null].filter(Boolean);
  return {
    success: true,
    message: `On it. I'm pulling sold comps and the absorption rate for ${address}` +
      (num(data.radius_miles) ? ` within ${num(data.radius_miles)} mile${num(data.radius_miles) === 1 ? "" : "s"}` : "") +
      `. The branded PDF will be ready in about a minute${to.length ? ` and emailed to ${to.join(" and ")}` : ""}.`,
    data: { report_id: id },
  };
};

async function findReport(data: Record<string, unknown>, context: ActionContext) {
  let q = wf(context).from("cma_reports").select("id, address, status, summary, requested_at").order("requested_at", { ascending: false }).limit(1);
  const address = String(data.property_address ?? data.address ?? "").trim();
  if (address) q = q.ilike("address", `%${address.split(",")[0]}%`);
  const { data: rows } = await q;
  return (rows ?? [])[0] as { id: string; address: string; status: string; summary: string | null } | undefined;
}

const handleGetCma: ActionHandler = async (data, context) => {
  const r = await findReport(data, context);
  if (!r) return { success: false, message: "I don't have a CMA for that address yet. Want me to pull one?" };
  if (r.status === "requested") return { success: true, message: `The CMA for ${r.address} is still building. Give it a minute.` };
  if (r.status !== "ready") return { success: true, message: r.summary ?? `The CMA for ${r.address} needs more details.` };
  return { success: true, message: r.summary ?? "", data: { report_id: r.id, pdf_url: `/api/cma/${r.id}/pdf` } };
};

const handleSendCma: ActionHandler = async (data, context) => {
  const clients = emails(data.client_emails);
  if (clients.length === 0) return { success: false, message: "Which email should I send it to?" };
  const r = await findReport(data, context);
  if (!r || r.status !== "ready") return { success: false, message: "That CMA isn't ready yet." };
  const { error } = await wf(context).rpc("send_cma", { p_report_id: r.id, p_client_emails: clients });
  if (error) return { success: false, message: `I couldn't send it: ${error.message}` };
  return { success: true, message: `Sending the CMA for ${r.address} to ${clients.join(" and ")}.` };
};

export function registerCmaHandlers(): void {
  registerAction("PREPARE_CMA", handlePrepareCma);
  registerAction("GET_CMA", handleGetCma);
  registerAction("SEND_CMA", handleSendCma);
}
