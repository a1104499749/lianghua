/**
 * Indicator API service.
 */

import apiClient from './apiClient';
import type { KLineCalcInput } from '../types/indicator';

/** Indicator data response from backend */
export interface IndicatorDataResponse {
  code: string;
  indicator: string;
  params: Record<string, number>;
  data: KLineCalcInput[];
}

export const indicatorService = {
  /** Get indicator data for a stock */
  getIndicator: (
    code: string,
    indicator: string,
    params?: Record<string, number>,
  ): Promise<IndicatorDataResponse> =>
    apiClient.get(`/api/indicator/${code}`, {
      params: { indicator, ...params },
    }),
};
