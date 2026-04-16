import { z } from "zod";

export const prospectSourceEnum = z.enum(["expired", "fsbo", "pre_foreclosure", "equity_search", "absentee", "manual", "csv"]);
export const prospectStageEnum = z.enum(["new", "researching", "outreach", "responded", "appointment", "converting", "archived"]);

export const createProspectSchema = z.object({
  owner_first_name: z.string().min(1, "Owner name is required"),
  owner_last_name: z.string().optional(),
  owner_phone: z.string().optional(),
  owner_email: z.string().email().optional().or(z.literal("")),
  property_address: z.string().min(1, "Property address is required"),
  city: z.string().optional(),
  state: z.string().optional(),
  zip: z.string().optional(),
  estimated_value: z.coerce.number().positive().optional(),
  estimated_equity: z.coerce.number().optional(),
  equity_percent: z.coerce.number().min(0).max(100).optional(),
  ownership_years: z.coerce.number().nonnegative().optional(),
  property_type: z.string().optional(),
  source: prospectSourceEnum,
  motivation_signals: z.array(z.string()).default([]),
});

export type CreateProspectInput = z.infer<typeof createProspectSchema>;

export const updateProspectSchema = z.object({
  stage: prospectStageEnum.optional(),
  prospect_score: z.number().min(0).max(100).optional(),
  outreach_status: z.string().optional(),
  response_intent: z.string().optional(),
  do_not_contact: z.boolean().optional(),
  owner_phone: z.string().optional(),
  owner_email: z.string().optional(),
  drafted_message: z.string().optional(),
  ai_summary: z.string().optional(),
});

export type UpdateProspectInput = z.infer<typeof updateProspectSchema>;
