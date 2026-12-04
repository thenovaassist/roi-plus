import { createServiceRoleClient } from "@/lib/supabase/server";

interface SendSMSResult {
  success: boolean;
  message: string;
  sid?: string;
}

export async function sendSMS(
  organizationId: string,
  to: string,
  body: string
): Promise<SendSMSResult> {
  const supabase = createServiceRoleClient();

  // Get Twilio credentials from integrations
  const { data: integration } = await supabase
    .from("integrations")
    .select("credentials")
    .eq("organization_id", organizationId)
    .eq("provider", "twilio")
    .eq("status", "connected")
    .single();

  if (!integration?.credentials) {
    return { success: false, message: "Twilio not connected. Go to Settings \u2192 Integrations to connect." };
  }

  const creds = integration.credentials as { account_sid: string; auth_token: string; phone_number: string };

  if (!creds.account_sid || !creds.auth_token || !creds.phone_number) {
    return { success: false, message: "Twilio credentials incomplete. Reconnect in Settings." };
  }

  try {
    const url = `https://api.twilio.com/2010-04-01/Accounts/${creds.account_sid}/Messages.json`;
    const auth = Buffer.from(`${creds.account_sid}:${creds.auth_token}`).toString("base64");

    const response = await fetch(url, {
      method: "POST",
      headers: {
        Authorization: `Basic ${auth}`,
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: new URLSearchParams({
        To: to,
        From: creds.phone_number,
        Body: body,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      return { success: false, message: `Twilio error: ${error.message ?? response.statusText}` };
    }

    const result = await response.json();
    return { success: true, message: "Text sent", sid: result.sid };
  } catch (error) {
    return { success: false, message: `Failed to send: ${error instanceof Error ? error.message : "Unknown error"}` };
  }
}
