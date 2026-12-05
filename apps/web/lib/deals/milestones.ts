export interface MilestoneTemplate {
  name: string;
  label: string;
  sort_order: number;
}

export const buyerMilestones: MilestoneTemplate[] = [
  { name: "contract_executed", label: "Contract Executed", sort_order: 1 },
  { name: "earnest_money_due", label: "Earnest Money Due", sort_order: 2 },
  { name: "option_period_end", label: "Option Period End", sort_order: 3 },
  { name: "inspection_complete", label: "Inspection Complete", sort_order: 4 },
  { name: "appraisal_ordered", label: "Appraisal Ordered", sort_order: 5 },
  { name: "appraisal_due", label: "Appraisal Due", sort_order: 6 },
  { name: "financing_deadline", label: "Financing Approval Deadline", sort_order: 7 },
  { name: "title_commitment", label: "Title Commitment Due", sort_order: 8 },
  { name: "survey_due", label: "Survey Due", sort_order: 9 },
  { name: "final_walkthrough", label: "Final Walkthrough", sort_order: 10 },
  { name: "clear_to_close", label: "Clear to Close", sort_order: 11 },
  { name: "projected_close", label: "Projected Close Date", sort_order: 12 },
];

export const sellerMilestones: MilestoneTemplate[] = [
  { name: "contract_executed", label: "Contract Executed", sort_order: 1 },
  { name: "earnest_money_received", label: "Earnest Money Received", sort_order: 2 },
  { name: "option_period_end", label: "Option Period End", sort_order: 3 },
  { name: "inspection_repairs", label: "Inspection — Repair Negotiations", sort_order: 4 },
  { name: "appraisal", label: "Appraisal", sort_order: 5 },
  { name: "buyer_financing", label: "Buyer Financing Status", sort_order: 6 },
  { name: "title_clear", label: "Title Clear", sort_order: 7 },
  { name: "final_walkthrough", label: "Final Walkthrough", sort_order: 8 },
  { name: "projected_close", label: "Projected Close Date", sort_order: 9 },
];

export function getMilestoneTemplates(dealType: "buyer" | "seller" | "dual"): MilestoneTemplate[] {
  switch (dealType) {
    case "buyer":
      return buyerMilestones;
    case "seller":
      return sellerMilestones;
    case "dual":
      return buyerMilestones;
    default:
      return buyerMilestones;
  }
}
