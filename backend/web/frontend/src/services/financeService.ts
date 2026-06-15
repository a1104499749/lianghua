/**
 * Financial data API service.
 */

import apiClient from './apiClient';
import type {
  IncomeStatement,
  BalanceSheet,
  CashFlowStatement,
  CompanyProfile,
  FinanceOverview,
} from '../types/finance';

export const financeService = {
  /** Get income statement */
  getIncome: (code: string): Promise<IncomeStatement[]> =>
    apiClient.get(`/api/finance/${code}/income`),

  /** Get balance sheet */
  getBalance: (code: string): Promise<BalanceSheet[]> =>
    apiClient.get(`/api/finance/${code}/balance`),

  /** Get cash flow statement */
  getCashflow: (code: string): Promise<CashFlowStatement[]> =>
    apiClient.get(`/api/finance/${code}/cashflow`),

  /** Get company profile */
  getProfile: (code: string): Promise<CompanyProfile> =>
    apiClient.get(`/api/finance/${code}/profile`),

  /** Get finance overview (all-in-one) */
  getOverview: (code: string): Promise<FinanceOverview> =>
    apiClient.get(`/api/finance/${code}/overview`),

  /** Sync financial data from Futu */
  syncFinance: (code: string): Promise<{ message: string }> =>
    apiClient.post(`/api/finance/${code}/sync`),

  // ── Phase 4: dashboard endpoints ──
  getMetrics: async (code: string) =>
    (await import('./analysisService')).default.getFinanceMetrics(code),
  getTrend: async (code: string, metric: string) =>
    (await import('./analysisService')).default.getFinanceTrend(code, metric as never),
  getPeerComparison: async (code: string, peers?: string[]) =>
    (await import('./analysisService')).default.getPeerComparison(code, peers),
};
