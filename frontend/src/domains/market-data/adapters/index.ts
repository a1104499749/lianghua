/**
 * Barrel export — importing this file triggers all 7 adapter self-registrations.
 * Without this, ChartTypeRegistry is empty and the Engine throws.
 */
import './CandlestickAdapter';
import './LineAdapter';
import './HeikinAshiAdapter';
import './HollowCandleAdapter';
import './OHLCBarAdapter';
import './AreaAdapter';
import './TimeShareAdapter';

export type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
export { ChartTypeRegistry } from './ChartTypeRegistry';
export { getCompatibleIndicators, isCompatible } from './CompatibilityMatrix';
