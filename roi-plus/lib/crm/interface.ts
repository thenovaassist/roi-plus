export interface CRMContact {
  external_id: string;
  first_name: string;
  last_name: string | null;
  email: string | null;
  phone: string | null;
  tags: string[];
  source: string | null;
  stage: string | null;
}

export interface CRMAdapter {
  name: string;
  fetchContacts(since?: Date): Promise<CRMContact[]>;
  pushContact(contact: CRMContact): Promise<void>;
}
