/**
 * Financial data types.
 */

/** Financial report type */
export type ReportType = 'income' | 'balance' | 'cashflow' | 'profile';

/** Income statement data */
export interface IncomeStatement {
  report_date: string;
  revenue: number;
  cost_of_revenue: number;
  gross_profit: number;
  operating_profit: number;
  total_profit: number;
  net_profit: number;
  net_profit_excluding: number;
  basic_eps: number;
  diluted_eps: number;
}

/** Balance sheet data */
export interface BalanceSheet {
  report_date: string;
  total_assets: number;
  total_liabilities: number;
  shareholders_equity: number;
  current_assets: number;
  current_liabilities: number;
  cash_and_equivalents: number;
  fixed_assets: number;
  debt_ratio: number;
  current_ratio: number;
}

/** Cash flow statement data */
export interface CashFlowStatement {
  report_date: string;
  operating_cashflow: number;
  investing_cashflow: number;
  financing_cashflow: number;
  net_cashflow: number;
  capex: number;
  free_cashflow: number;
  ending_cash: number;
}

/** Company profile data */
export interface CompanyProfile {
  code: string;
  name: string;
  market: string;
  industry: string;
  sector: string;
  listing_date: string;
  total_shares: number;
  circulating_shares: number;
  market_cap: number;
  pe_ratio: number;
  pb_ratio: number;
  dividend_yield: number;
  description: string;
}

/** Financial overview (combined) */
export interface FinanceOverview {
  code: string;
  name: string;
  latest_income: IncomeStatement | null;
  latest_balance: BalanceSheet | null;
  latest_cashflow: CashFlowStatement | null;
  profile: CompanyProfile | null;
}

/** Chart type for finance trend chart */
export type FinanceChartType = 'revenue' | 'profit' | 'cashflow' | 'eps';

/** Finance trend data point */
export interface FinanceTrendPoint {
  label: string;
  value: number;
  secondary_value?: number;
}

/** Finance metric key (Phase 4 dashboard) */
export type FinanceMetricKey =
  | 'revenue'
  | 'net_profit'
  | 'roe'
  | 'gross_margin'
  | 'operating_cashflow';

/** Finance metric card data (Phase 4 dashboard) */
export interface FinanceMetricCard {
  key: FinanceMetricKey;
  label: string;
  value: number;
  unit: string;
  display_value: string;
  yoy_pct: number;
  qoq_pct: number;
}

/** Finance metrics response (Phase 4 dashboard) */
export interface FinanceMetricsResponse {
  code: string;
  report_date: string;
  metrics: FinanceMetricCard[];
}

/** Finance trend response (Phase 4 dashboard) */
export interface FinanceTrendResponse {
  code: string;
  metric: FinanceMetricKey;
  points: FinanceTrendPoint[];
}

/** Peer comparison row (Phase 4 dashboard) */
export interface FinancePeerRow {
  code: string;
  name: string;
  is_target: boolean;
  revenue: number;
  net_profit: number;
  roe_pct: number;
  roa_pct: number;
  gross_margin_pct: number;
  pe: number;
  pb: number;
  pe_percentile: number;
}

/** Peer comparison response (Phase 4 dashboard) */
export interface FinancePeerResponse {
  code: string;
  industry_median_pe: number;
  rows: FinancePeerRow[];
}
