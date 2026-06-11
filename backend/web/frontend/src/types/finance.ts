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
