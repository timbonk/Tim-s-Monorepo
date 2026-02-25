export interface BillingCycle {
  year: number;
  month: number;
}

export interface BillingMetricsRequest {
  billing_cycle: BillingCycle;
  team_id?: string;
}

export interface CardMetrics {
  calls_total: number;
  billed_minutes_total: number;
  sms_sent_total: number;
}

export interface PricedItem {
  sku_code: string;
  name: string;
  unit_name: string;
  unit_price_usd: string;
  sku_count: number;
  cost_usd: string;
  usage_cost_usd?: string;
  min_monthly_commitment_usd?: string;
  commitment_applied?: boolean;
}

export interface Totals {
  total_cost_usd: string;
  currency: string;
}

export interface BillingMetricsResponse {
  cards: CardMetrics;
  priced_items: PricedItem[];
  totals: Totals;
}
