/**
 * Barrel export for all ChartTypeAdapters.
 *
 * Importing this file triggers each adapter's self-registration
 * with ChartTypeRegistry at module load time. Without this, the
 * registry is empty and KLineChart fails with
 * "No adapter registered for chart type ...".
 *
 * Usage: `import './adapters';` at the top of KLineChart.tsx.
 */

// Self-register all adapters (side effects in each module)
import './CandlestickAdapter';
import './LineAdapter';
import './HeikinAshiAdapter';
import './HollowCandleAdapter';
import './OHLCBarAdapter';
import './AreaAdapter';
import './TimeShareAdapter';

// Re-export registry & types for convenient imports
export { ChartTypeRegistry } from './ChartTypeRegistry';
export { isCompatible, getCompatibleIndicators } from './CompatibilityMatrix';
export type { ChartTypeAdapter, IndicatorCompatibility } from './ChartTypeAdapter';
