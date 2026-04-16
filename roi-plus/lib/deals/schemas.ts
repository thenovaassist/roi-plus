import { z } from "zod";

export const dealTypeEnum = z.enum(["buyer", "seller", "dual"]);
export const dealStatusEnum = z.enum(["active", "pending", "closed", "fallen_through", "archived"]);

export const createDealSchema = z.object({
  type: dealTypeEnum,
  property_address: z.string().min(1, "Property address is required"),
  city: z.string().optional(),
  state: z.string().optional(),
  zip: z.string().optional(),
  contract_price: z.coerce.number().positive().optional(),
  earnest_money: z.coerce.number().nonnegative().optional(),
  option_fee: z.coerce.number().nonnegative().optional(),
  contract_date: z.string().optional(),
  projected_close_date: z.string().optional(),
  client_contact_id: z.string().uuid().optional(),
  client_first_name: z.string().min(1, "Client first name is required"),
  client_last_name: z.string().optional(),
});

export const updateDealSchema = createDealSchema.omit({ client_first_name: true, client_last_name: true }).partial().extend({
  status: dealStatusEnum.optional(),
});

export type CreateDealInput = z.infer<typeof createDealSchema>;
export type UpdateDealInput = z.infer<typeof updateDealSchema>;

export const milestoneStatusEnum = z.enum(["upcoming", "complete", "overdue", "at_risk"]);

export const createMilestoneSchema = z.object({
  name: z.string().min(1, "Milestone name is required"),
  label: z.string().min(1, "Label is required"),
  milestone_date: z.string().optional(),
  notes: z.string().optional(),
  is_custom: z.boolean().default(true),
  sort_order: z.number().int().default(0),
});

export const updateMilestoneSchema = z.object({
  milestone_date: z.string().optional(),
  status: milestoneStatusEnum.optional(),
  completed_at: z.string().nullable().optional(),
  notes: z.string().nullable().optional(),
  calendar_synced: z.boolean().optional(),
  sort_order: z.number().int().optional(),
});

export type CreateMilestoneInput = z.infer<typeof createMilestoneSchema>;
export type UpdateMilestoneInput = z.infer<typeof updateMilestoneSchema>;

export const stakeholderRoleEnum = z.enum([
  "buyer", "seller", "buyer_agent", "seller_agent",
  "lender", "title", "inspector", "appraiser", "attorney", "other",
]);

export const createStakeholderSchema = z.object({
  role: stakeholderRoleEnum,
  name: z.string().min(1, "Name is required"),
  email: z.string().email().optional().or(z.literal("")),
  phone: z.string().optional(),
  company: z.string().optional(),
});

export type CreateStakeholderInput = z.infer<typeof createStakeholderSchema>;

export const addNoteSchema = z.object({
  content: z.string().min(1, "Note cannot be empty"),
});

export type AddNoteInput = z.infer<typeof addNoteSchema>;
