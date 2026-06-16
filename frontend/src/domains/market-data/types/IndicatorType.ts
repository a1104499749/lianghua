/**
 * Indicator compatibility for chart types.
 *
 * - 'full': supports both overlay (e.g. MA) and independent (e.g. MACD, RSI) indicators
 * - 'overlay_only': supports only overlay indicators (e.g. timeshare)
 * - 'none': no indicator support
 */
export type IndicatorCompatibility = 'full' | 'overlay_only' | 'none';

/**
 * Indicator types — must match backend v2 `domains/factor` IndicatorType enum.
 * V2 splits indicators into overlay vs independent categories; the chart engine
 * routes them to the right pane.
 */
export type IndicatorType = 'overlay' | 'independent';
