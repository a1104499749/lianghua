/**
 * Indicator API service.
 */

import apiClient from './apiClient';
import type { KLineCalcInput } from '../types/indicator';

/** Indicator data response from backend (after apiClient unwraps) */
export interface IndicatorDataResponse {
  stock_code: string;
  indicators: Record<string, any>;
}

export const indicatorService = {
  /** Get indicator data for a stock */
  getIndicator: (
    code: string,
    indicator: string,
    params?: Record<string, number>,
  ): Promise<IndicatorDataResponse> =>
    apiClient.get(`/api/indicator/${code}`, {
      params: { indicators: indicator, ...params },
    }),
};
