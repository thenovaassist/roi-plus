-- Add persona_gender column to roleplay_scenarios
alter table public.roleplay_scenarios
  add column if not exists persona_gender text check (persona_gender in ('male', 'female', 'neutral'));

-- Backfill gender for all 40 scenarios based on persona_name
update public.roleplay_scenarios set persona_gender = 'female' where id in (
  'listing_warm_referral',     -- Linda
  'listing_price_reduction',   -- Karen
  'listing_last_dollar',       -- Patricia
  'listing_low_appraisal',     -- Angela
  'buyer_first_time',          -- Jessica & Marcus (mixed couple — use female)
  'buyer_offer_rejected',      -- Samantha
  'buyer_remorse',             -- Amanda
  'buyer_multiple_offer_loss', -- Nicole
  'wholesale_distressed',      -- Maria
  'wholesale_think_about_it',  -- Diane
  'wholesale_probate',         -- Christina
  'wholesale_condition',       -- Dorothy
  'prospect_cold_expired',     -- Veronica
  'prospect_cold_fsbo',        -- Rachel
  'prospect_referral',         -- Elena
  'prospect_open_house',       -- Lisa
  'difficult_angry_seller',    -- Rebecca
  'difficult_divorce',         -- Mark & Sarah (mixed — use female)
  'difficult_death',           -- Catherine
  'difficult_dual_agency'      -- Jennifer
);

update public.roleplay_scenarios set persona_gender = 'male' where id in (
  'listing_expired',           -- Robert
  'listing_fsbo',              -- Steve
  'listing_commission',        -- David
  'listing_competing_agent',   -- Michael
  'listing_overpriced',        -- Frank
  'listing_cancel',            -- James
  'buyer_not_ready',           -- Tyler
  'buyer_market_timing',       -- Derek
  'buyer_appraisal_gap',       -- Carlos
  'buyer_zillow',              -- Ryan
  'buyer_commission_discount', -- Brian
  'buyer_relocation',          -- Sergeant Williams
  'wholesale_low_offer',       -- Tony
  'wholesale_tired_landlord',  -- Greg
  'wholesale_competing_investor', -- Marcus
  'wholesale_retail_price',    -- Lawrence
  'prospect_circle',           -- Tom
  'prospect_online_lead',      -- Jordan
  'prospect_door_knock',       -- George
  'difficult_marketing'        -- Victor
);

-- Default any remaining to neutral (just in case)
update public.roleplay_scenarios set persona_gender = 'neutral' where persona_gender is null;
