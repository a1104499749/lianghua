/**
 * indicators barrel export.
 *
 * Exports the IndicatorRegistry (Map-based) and all shared types.
 * Individual calc functions are NOT exported — use IndicatorRegistry.get(id).calc
 * to access them.
 */

export { IndicatorRegistry } from './registry';
export { IndicatorCalcCache, toKLineBars, extractSeries } from './cache';
export type {
  IndicatorCalcFn,
  IndicatorDefinition,
  IndicatorPoint,
  IndicatorSeriesConfig,
  KLineBar,
  MultiValuePoint,
} from './types';
