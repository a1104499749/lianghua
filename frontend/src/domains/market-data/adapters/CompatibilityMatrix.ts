/**
 * CompatibilityMatrix - Chart type x Indicator type compatibility rules.
 */
import type { ChartTypeVariant, IndicatorType } from '../types';

export function isCompatible(chartType: ChartTypeVariant, indicatorType: IndicatorType): boolean {
  return getCompatibleIndicators(chartType).includes(indicatorType);
}

export function getCompatibleIndicators(chartType: ChartTypeVariant): IndicatorType[] {
  if (chartType === 'timeshare') {
    return ['overlay'];
  }
  return ['overlay', 'independent'];
}
