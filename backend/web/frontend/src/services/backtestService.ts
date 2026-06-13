/**
 * Backtest API service.
 */

import apiClient from './apiClient';
import type { BacktestParams, BacktestResult, BacktestSummary } from '../types/backtest';

export const backtestService = {
  /** Run backtest for a single stock */
  runBacktest: (code: string, params: BacktestParams): Promise<BacktestResult> =>
    apiClient.get(`/api/backtest/${code}`, { params }),

  /** Get list of backtest results */
  getBacktestResults: (): Promise<BacktestSummary[]> =>
    apiClient.get<BacktestSummary[]>('/api/backtest_results'),

  /** Run backtest for all stocks */
  runAllBacktest: (): Promise<{ message: string }> =>
    apiClient.post('/api/backtest_all'),
};
