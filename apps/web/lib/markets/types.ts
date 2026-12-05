export interface SubmarketProfile {
  name: string;
  character: string;
  price_range: string;
  key_areas: string[];
  schools: string;
  selling_points: string;
}

export interface MarketProfile {
  city: string;
  state: string;
  metro_area?: string;
  market_overview: string;
  median_price: number;
  median_price_per_sqft: number;
  average_dom: number;
  appreciation_yoy: number;
  buyer_profiles: string[];
  submarkets: SubmarketProfile[];
  common_features: string[];
  talking_points: {
    buyers: string;
    sellers: string;
    investors: string;
    [audience: string]: string;
  };
  generated_at: string;
  model: string;
}

export interface UserMarket {
  id: string;
  city: string;
  state: string;
  submarkets: string[];
  profile: MarketProfile;
  custom_notes?: string;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface UserMarketsPrefs {
  primary_market_id?: string;
  markets: UserMarket[];
}
