export interface ProviderConfig {
  id: string;
  name: string;
  description: string;
  type: "email" | "crm" | "calendar" | "sms" | "data";
  icon: string; // Lucide icon name
  authType: "api_key" | "oauth" | "api_key_and_phone";
  fields: { key: string; label: string; placeholder: string; type: "text" | "password"; required: boolean }[];
  comingSoon?: boolean;
}

export const providers: ProviderConfig[] = [
  {
    id: "fub",
    name: "Follow Up Boss",
    description: "Bi-directional contact sync with Follow Up Boss CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your FUB API key", type: "password", required: true },
    ],
  },
  {
    id: "twilio",
    name: "Twilio",
    description: "Send SMS text messages directly from ROI+",
    type: "sms",
    icon: "MessageSquare",
    authType: "api_key_and_phone",
    fields: [
      { key: "account_sid", label: "Account SID", placeholder: "ACxxxxxxxxxx", type: "text", required: true },
      { key: "auth_token", label: "Auth Token", placeholder: "Your auth token", type: "password", required: true },
      { key: "phone_number", label: "Phone Number", placeholder: "+19155551234", type: "text", required: true },
    ],
  },
  {
    id: "google",
    name: "Google",
    description: "Connect Gmail and Google Calendar",
    type: "email",
    icon: "Mail",
    authType: "oauth",
    fields: [],
    comingSoon: true,
  },
  {
    id: "microsoft",
    name: "Microsoft",
    description: "Connect Outlook and Microsoft Calendar",
    type: "email",
    icon: "Mail",
    authType: "oauth",
    fields: [],
    comingSoon: true,
  },
  {
    id: "kvcore",
    name: "KVCore",
    description: "Contact sync with KVCore CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your KVCore API key", type: "password", required: true },
    ],
    comingSoon: true,
  },
  {
    id: "liondesk",
    name: "LionDesk",
    description: "Contact sync with LionDesk CRM",
    type: "crm",
    icon: "Users",
    authType: "api_key",
    fields: [
      { key: "api_key", label: "API Key", placeholder: "Your LionDesk API key", type: "password", required: true },
    ],
    comingSoon: true,
  },
];

export function getProvider(id: string): ProviderConfig | undefined {
  return providers.find((p) => p.id === id);
}

export function getProvidersByType(type: string): ProviderConfig[] {
  return providers.filter((p) => p.type === type);
}
