import type { CRMAdapter, CRMContact } from "@/lib/crm/interface";

export class FUBAdapter implements CRMAdapter {
  name = "Follow Up Boss";
  private apiKey: string;
  private baseUrl = "https://api.followupboss.com/v1";

  constructor(apiKey: string) {
    this.apiKey = apiKey;
  }

  async fetchContacts(since?: Date): Promise<CRMContact[]> {
    const params = new URLSearchParams({ limit: "100", sort: "updated" });
    if (since) {
      params.set("updatedAfter", since.toISOString());
    }

    const response = await fetch(`${this.baseUrl}/people?${params}`, {
      headers: {
        Authorization: `Basic ${Buffer.from(`${this.apiKey}:`).toString("base64")}`,
        Accept: "application/json",
      },
    });

    if (!response.ok) {
      throw new Error(`FUB API error: ${response.status} ${response.statusText}`);
    }

    const data = await response.json();
    const people = data.people ?? [];

    return people.map((p: any) => ({
      external_id: String(p.id),
      first_name: p.firstName ?? "Unknown",
      last_name: p.lastName ?? null,
      email: p.emails?.[0]?.value ?? null,
      phone: p.phones?.[0]?.value ?? null,
      tags: p.tags ?? [],
      source: p.source ?? null,
      stage: p.stage ?? null,
    }));
  }

  async pushContact(contact: CRMContact): Promise<void> {
    const body: any = {
      firstName: contact.first_name,
      lastName: contact.last_name,
      tags: contact.tags,
    };

    if (contact.email) body.emails = [{ value: contact.email }];
    if (contact.phone) body.phones = [{ value: contact.phone }];

    const response = await fetch(`${this.baseUrl}/people`, {
      method: "POST",
      headers: {
        Authorization: `Basic ${Buffer.from(`${this.apiKey}:`).toString("base64")}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      throw new Error(`FUB push failed: ${response.status}`);
    }
  }
}
