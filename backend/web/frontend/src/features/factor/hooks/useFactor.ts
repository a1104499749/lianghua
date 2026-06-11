/**
 * useFactor - Hook for factor analysis operations.
 */

import { useApiQuery, useApiMutation } from '@/hooks/useApi';
import { factorService } from '@/services/factorService';
import type {
  FactorCalcRequest,
  StockPickerConfig,
} from '@/types/factor';
import { STALE_TIMES } from '@/config/constants';

/** Get available factors */
export function useFactors() {
  return useApiQuery(
    ['factors', 'list'],
    () => factorService.getFactors(),
    { staleTime: STALE_TIMES.factors }
  );
}

/** Calculate factor values */
export function useCalculateFactor() {
  return useApiMutation(
    (request: FactorCalcRequest) => factorService.calculate(request)
  );
}

/** IC analysis */
export function useICAnalysis() {
  return useApiMutation(
    ({ factorId, codes }: { factorId: string; codes?: string[] }) =>
      factorService.icAnalysis(factorId, codes)
  );
}

/** Layer backtest */
export function useLayerBacktest() {
  return useApiMutation(
    ({ factorId, nGroups }: { factorId: string; nGroups?: number }) =>
      factorService.layerBacktest(factorId, nGroups)
  );
}

/** Factor decay analysis */
export function useFactorDecay() {
  return useApiMutation(
    ({ factorId, maxDays }: { factorId: string; maxDays?: number }) =>
      factorService.factorDecay(factorId, maxDays)
  );
}

/** Multi-factor stock picker */
export function useStockPicker() {
  return useApiMutation(
    (config: StockPickerConfig) => factorService.pickStocks(config)
  );
}
