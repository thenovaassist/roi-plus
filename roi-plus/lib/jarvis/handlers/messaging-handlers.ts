import type { ActionHandler } from "@/lib/jarvis/action-types";
import { resolveContact } from "@/lib/jarvis/deal-resolver";
import { registerAction } from "@/lib/jarvis/action-executor";
import { sendSMS } from "@/lib/messaging/twilio";

const handleSendText: ActionHandler = async (data, context) => {
  let phone = data.phone_number as string;
  let contactName = "the contact";

  // If no direct phone, try to resolve contact
  if (!phone) {
    const resolved = await resolveContact(data, context);
    if (!resolved.found) {
      return { success: false, message: "I couldn't find that contact. What's their phone number?" };
    }

    const { data: contact } = await context.supabase
      .from("contacts")
      .select("phone, first_name, last_name")
      .eq("id", resolved.contact_id)
      .single();

    if (!contact?.phone) {
      return { success: false, message: `${resolved.name} doesn't have a phone number on file.` };
    }

    phone = contact.phone;
    contactName = resolved.name;
  }

  const messageContent = data.message_content as string ?? data.content as string;
  if (!messageContent) {
    return { success: false, message: "What should the text say?" };
  }

  const result = await sendSMS(context.organizationId, phone, messageContent);

  if (result.success) {
    // Log the activity
    await context.supabase.from("activities").insert({
      organization_id: context.organizationId,
      entity_type: "contact",
      entity_id: (data.contact_id as string) ?? null,
      activity_type: "text",
      content: `Text sent to ${contactName}: ${messageContent}`,
      author_type: "jarvis",
      author_id: context.userId,
    } as any);

    return { success: true, message: `Text sent to ${contactName}.` };
  }

  // Fallback: create a task if Twilio isn't connected
  if (result.message.includes("not connected")) {
    await context.supabase.from("tasks").insert({
      organization_id: context.organizationId,
      user_id: context.userId,
      title: `Send text to ${contactName}: ${messageContent.substring(0, 50)}...`,
      description: `To: ${phone}\nMessage: ${messageContent}`,
      source: "jarvis",
    } as any);

    return {
      success: true,
      message: `Twilio isn't connected yet, so I've added this to your tasks. Connect Twilio in Settings to send texts directly.`,
    };
  }

  return { success: false, message: result.message };
};

const handleDraftEmail: ActionHandler = async (data, context) => {
  const content = data.content as string ?? data.message_content as string;
  const subject = data.subject as string ?? "Follow up";

  if (!content) return { success: false, message: "What should the email say?" };

  // Save as a task for now (email integration in Plan B2)
  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Send email: ${subject}`,
    description: `Subject: ${subject}\n\n${content}`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `Email draft saved as a task. Connect your email in Settings to send directly.`,
  };
};

const handleSendBulkMessage: ActionHandler = async (data, context) => {
  const description = data.description as string ?? data.content as string ?? "Bulk outreach";

  await context.supabase.from("tasks").insert({
    organization_id: context.organizationId,
    user_id: context.userId,
    title: `Bulk outreach: ${description.substring(0, 60)}`,
    description: `Jarvis workflow request: ${description}\n\nBulk messaging requires setup. Go to Settings to configure.`,
    source: "jarvis",
  } as any);

  return {
    success: true,
    message: `I've saved this outreach request as a task. Bulk messaging workflows are coming soon.`,
  };
};

export function registerMessagingHandlers(): void {
  registerAction("SEND_TEXT", handleSendText);
  registerAction("DRAFT_EMAIL", handleDraftEmail);
  registerAction("SEND_BULK_MESSAGE", handleSendBulkMessage);
}
