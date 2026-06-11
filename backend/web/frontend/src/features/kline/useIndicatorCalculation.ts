/**
 * useIndicatorCalculation - Hook to calculate active indicators from K-line data.
 * Bridges the indicator registry calculations with the chart rendering layer.
 */

import { useMemo } from 'react';
import { useIndicatorStore } from '@/stores/useIndicatorStore';
import { useStockStore } from '@/stores/useStockStore';
import { useAppStore } from '@/stores/useAppStore';
import { indicatorRegistry } from '@/features/indicators/indicatorRegistry';
import { isCompatible } from './adapters/CompatibilityMatrix';
import type { KLineDataPoint } from '@/types/kline';
import type { KLineCalcInput, IndicatorCalcResult, SimpleIndicatorPoint } from '@/types/indicator';

/** Color palette for overlay indicator lines */
const OVERLAY_COLORS: Record<string, string[]> = {
  MA: ['#F59E0B', '#3B82F6', '#8B5CF6', '#EC4899', '#10B981', '#EF4444', '#06B6D4', '#F97316'],
  EMA: ['#F59E0B', '#3B82F6', '#10B981', '#EC4899'],
  BOLL: ['#3B82F6', '#F59E0B', '#EF4444'],
  SAR: ['#8B5CF6'],
  VWAP: ['#06B6D4'],
};

/** Color palette for independent indicator lines */
const INDEPENDENT_COLORS: Record<string, Record<string, string>> = {
  MACD: { macd: '#3B82F6', signal: '#F59E0B', histogram: '#6B7280' },
  RSI: { value: '#8B5CF6' },
  KDJ: { k: '#3B82F6', d: '#F59E0B', j: '#EF4444' },
  ATR: { value: '#10B981' },
  OBV: { value: '#06B6D4' },
  WR: { value: '#EC4899' },
  CCI: { value: '#F97316' },
  DMI: { pdi: '#10B981', mdi: '#EF4444', adx: '#F59E0B' },
  BIAS: { bias6: '#3B82F6', bias12: '#F59E0B', bias24: '#EF4444' },
  TRIX: { trix: '#8B5CF6', signal: '#F59E0B' },
  DMA: { dma: '#3B82F6', ama: '#F59E0B' },
  ROC: { roc: '#10B981', rocma: '#F59E0B' },
};

/** A single line series for chart rendering */
export interface IndicatorLineSeries {
  id: string;
  label: string;
  color: string;
  data: SimpleIndicatorPoint[];
}

/** Result for a single independent indicator */
export interface IndependentIndicatorResult {
  id: string;
  label: string;
  series: IndicatorLineSeries[];
  /** For histogram-type indicators (MACD, etc.) */
  histogram?: IndicatorLineSeries;
}

/** Complete calculation results */
export interface IndicatorCalculationResults {
  overlayLines: IndicatorLineSeries[];
  independentResults: IndependentIndicatorResult[];
}

/** Normalize KLineDataPoint to KLineCalcInput */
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
 * Store format: { MA: { period: 5 }, MACD: { fast: 12, slow: 26, signal: 9 } }
 *
 * Falls back to param defaults from the registry definition when
 * store params are missing or empty for a given indicator.
 */
function resolveParams(indicatorId: string, storeParams: Record<string, number> | undefined): Record<string, number> {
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

/** Check if result is a MultiIndicatorSeries (Record<string, SimpleIndicatorPoint[]>) */
function isMultiSeries(result: IndicatorCalcResult): result is Record<string, SimpleIndicatorPoint[]> {
  if (Array.isArray(result)) return false;
  if (typeof result === 'object' && result !== null) {
    const keys = Object.keys(result);
    return keys.length > 0 && Array.isArray(result[keys[0]]);
  }
  return false;
}

/** Convert indicator calc result to a flat list of named line series */
function extractLineSeries(
  indicatorId: string,
  result: IndicatorCalcResult,
  colors: string[],
): IndicatorLineSeries[] {
  if (Array.isArray(result)) {
    // SimpleIndicatorPoint[]
    return [{
      id: indicatorId,
      label: indicatorId,
      color: colors[0] || '#3B82F6',
      data: result,
    }];
  }

  if (isMultiSeries(result)) {
    // Record<string, SimpleIndicatorPoint[]>
    const entries = Object.entries(result);
    return entries.map(([key, points], index) => ({
      id: `${indicatorId}_${key}`,
      label: key.toUpperCase(),
      color: colors[index % colors.length] || '#3B82F6',
      data: points,
    }));
  }

  return [];
}

/**
 * Hook: Calculate all active indicators from K-line data.
 */
export function useIndicatorCalculation(klineData: unknown): IndicatorCalculationResults {
  const { activeOverlay, activeIndependent, params } = useIndicatorStore();
  const chartType = useStockStore((s) => s.chartType);
  const addToast = useAppStore((s) => s.addToast);

  return useMemo(() => {
    // Validate klineData is actually an array
    if (!Array.isArray(klineData) || klineData.length === 0) {
      return { overlayLines: [], independentResults: [] };
    }

    const calcInput = toCalcInput(klineData as KLineDataPoint[]);
    const overlayLines: IndicatorLineSeries[] = [];
    const independentResults: IndependentIndicatorResult[] = [];

    // Calculate overlay indicators
    for (const indicatorId of activeOverlay) {
      // T03: CompatibilityMatrix check
      if (!isCompatible(chartType, 'overlay')) {
        addToast(`${indicatorId} 与当前图表类型不兼容`, 'warning');
        continue;
      }

      const def = indicatorRegistry.get(indicatorId);
      if (!def) continue;

      const indicatorParams = resolveParams(indicatorId, params[indicatorId]);
      const result = indicatorRegistry.calculate(indicatorId, calcInput, indicatorParams);
      if (!result) continue;

      const colors = OVERLAY_COLORS[indicatorId] || ['#3B82F6'];
      const lines = extractLineSeries(indicatorId, result, colors);
      overlayLines.push(...lines);
    }

    // Calculate independent indicators
    for (const indicatorId of activeIndependent) {
      // T03: CompatibilityMatrix check
      if (!isCompatible(chartType, 'independent')) {
        addToast(`${indicatorId} 与当前图表类型不兼容`, 'warning');
        continue;
      }

      const def = indicatorRegistry.get(indicatorId);
      if (!def) continue;

      const indicatorParams = resolveParams(indicatorId, params[indicatorId]);
      const result = indicatorRegistry.calculate(indicatorId, calcInput, indicatorParams);
      if (!result) continue;

      const colors = INDEPENDENT_COLORS[indicatorId] || {};
      const lines = extractLineSeries(indicatorId, result, Object.values(colors));

      // Detect histogram (MACD, ROC have histogram-like series)
      let histogram: IndicatorLineSeries | undefined;
      if (indicatorId === 'MACD' && isMultiSeries(result) && result.histogram) {
        histogram = {
          id: `${indicatorId}_histogram`,
          label: 'Histogram',
          color: colors.histogram || '#6B7280',
          data: result.histogram,
        };
      }

      independentResults.push({
        id: indicatorId,
        label: def.name,
        series: lines.filter((l) => !histogram || l.id !== histogram.id),
        histogram,
      });
    }

    return { overlayLines, independentResults };
  }, [klineData, activeOverlay, activeIndependent, params, chartType, addToast]);
}
