/**
 * useIndicatorCalculator - Upgraded indicator calculation hook.
 *
 * Returns a unified Map<string, IndicatorCalcResult> for all active indicators,
 * enabling flexible consumer-side processing (overlay vs. sub-panel rendering).
 *
 * Improvements over useIndicatorCalculation:
 * - Unified return format (Map by indicator ID)
 * - Strongly typed input/output
 * - Memoized for performance
 */

import { useMemo } from 'react';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import { indicatorRegistry } from '@/features/indicators/indicatorRegistry';
import type { KLineDataPoint } from '@/types/kline';
import type {
  KLineCalcInput,
  IndicatorCalcResult,
  SimpleIndicatorPoint,
} from '@/types/indicator';

/**
 * Normalize KLineDataPoint[] to KLineCalcInput[].
 * Strips any extra fields and ensures type compatibility with the registry.
 *
 * @param data - Raw K-line data points
 * @returns Normalized calculation input
 */
function toCalcInput(data: KLineDataPoint[]): KLineCalcInput[] {
  return data.map((d) => ({
    time_key: d.time_key,
    open: d.open,
    high: d.high,
    low: d.low,
    close: d.close,
    volume: d.volume,
  }));
}

/**
 * Resolve indicator params from the store (Record<string, number> format).
 *
 * Store format: { MA: { period: 5 }, MACD: { fast: 12, slow: 26, signal: 9 } }
 *
 * Falls back to param defaults from the registry definition when
 * store params are missing or empty for a given indicator.
 *
 * @param indicatorId - The indicator identifier (e.g. 'MA', 'MACD')
 * @param storeParams - Parameter values from the store (Record<string, number>)
 * @returns Resolved params as Record<string, number>
 */
function resolveParams(
  indicatorId: string,
  storeParams: Record<string, number> | undefined,
): Record<string, number> {
  const def = indicatorRegistry.get(indicatorId);
  if (!def) {
    return {};
  }

  // If store has params for this indicator, use them directly
  if (storeParams && Object.keys(storeParams).length > 0) {
    return { ...storeParams };
  }

  // Fall back to registry defaults
  const result: Record<string, number> = {};
  def.params.forEach((paramDef) => {
    result[paramDef.name] = paramDef.default;
  });
  return result;
}

/**
 * Hook: Calculate all active indicators and return results as a unified Map.
 *
 * @param data - K-line data points (raw format from API)
 * @returns Map keyed by indicator ID → IndicatorCalcResult
 */
export function useIndicatorCalculator(
  data: KLineDataPoint[],
): Map<string, IndicatorCalcResult> {
  const { activeOverlay, activeIndependent, params } = useIndicatorStore();

  return useMemo(() => {
    const results = new Map<string, IndicatorCalcResult>();

    // Validate input
    if (!Array.isArray(data) || data.length === 0) {
      return results;
    }

    const calcInput = toCalcInput(data);

    // Collect all active indicator IDs (overlay + independent)
    const allActiveIds = [...activeOverlay, ...activeIndependent];

    for (const indicatorId of allActiveIds) {
      const def = indicatorRegistry.get(indicatorId);
      if (!def) continue;

      const indicatorParams = resolveParams(indicatorId, params[indicatorId]);
      const result = indicatorRegistry.calculate(indicatorId, calcInput, indicatorParams);
      if (result === null) continue;

      results.set(indicatorId, result);
    }

    return results;
  }, [data, activeOverlay, activeIndependent, params]);
}

/**
 * Re-export toCalcInput and resolveParams for external use
 * (e.g. by panel rendering components).
 */
export { toCalcInput, resolveParams };
