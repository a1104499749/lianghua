/**
 * CompatibilityMatrix — Chart type × Indicator type compatibility rules.
 *
 * Defines which indicator types can be overlaid on which chart types.
 * Queried by KLineChart after adapter switch to hide incompatible indicators.
 *
 * T01: 基础架构
 * TODO: T02 面板重构后接入渲染层
 */

import type { ChartTypeVariant } from '@/types/common';
import type { IndicatorType } from '@/types/indicator';

/**
 * Returns whether a given chart type is compatible with an indicator type.
 */
export function isCompatible(chartType: ChartTypeVariant, indicatorType: IndicatorType): boolean {
  const compatibles = getCompatibleIndicators(chartType);
  return compatibles.includes(indicatorType);
}

/**
 * Returns the list of indicator types compatible with a chart type.
 *
 * Rules:
 *   - 'full' compatibility (candlestick, line, heikin_ashi, hollow_candle,
 *     ohlc_bar, area) supports BOTH overlay and independent indicators.
 *   - 'overlay_only' (timeshare) supports only overlay indicators.
 */
export function getCompatibleIndicators(chartType: ChartTypeVariant): IndicatorType[] {
  switch (chartType) {
    case 'timeshare':
      // TimeShare: only overlay indicators (MA, EMA, etc.) — no independent sub-charts
      return ['overlay'];

    case 'candlestick':
    case 'line':
    case 'heikin_ashi':
    case 'hollow_candle':
    case 'ohlc_bar':
    case 'area':
    default:
      // Full support: both overlay and independent indicators
      return ['overlay', 'independent'];
  }
}
