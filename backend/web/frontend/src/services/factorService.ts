/**
 * Factor analysis API service.
 */

import apiClient from './apiClient';
import type {
  FactorInfo,
  FactorValuePoint,
  ICAnalysisResult,
  LayerBacktestResult,
  FactorDecayResult,
  StockPickerConfig,
  StockPickerResponse,
  FactorCalcRequest,
} from '../types/factor';

export const factorService = {
  /** Get list of available factors */
  getFactors: (): Promise<FactorInfo[]> =>
    apiClient.get<{ success: boolean; data: FactorInfo[] }>('/api/factors/list').then((res) => {
      if (Array.isArray(res)) return res;
      return res?.data ?? [];
    }),

  /** Calculate factor values */
  calculate: (request: FactorCalcRequest): Promise<FactorValuePoint[]> =>
    apiClient.post('/api/factors/calculate', request),

  /** Run IC analysis */
  icAnalysis: (factorId: string, codes?: string[]): Promise<ICAnalysisResult> =>
    apiClient.post('/api/factors/ic_analysis', { factor_id: factorId, codes }),

  /** Run layer backtest */
  layerBacktest: (factorId: string, nGroups?: number): Promise<LayerBacktestResult> =>
    apiClient.post('/api/factors/layer_backtest', { factor_id: factorId, n_groups: nGroups }),

  /** Run factor decay analysis */
  factorDecay: (factorId: string, maxDays?: number): Promise<FactorDecayResult> =>
    apiClient.post('/api/factors/factor_decay', { factor_id: factorId, max_days: maxDays }),

  /** Multi-factor stock picker */
  pickStocks: (config: StockPickerConfig): Promise<StockPickerResponse> =>
    apiClient.post('/api/factors/pick_stocks', config),

  /** Clear factor cache */
  clearCache: (): Promise<{ message: string }> =>
    apiClient.post('/api/factors/clear_cache'),
};
