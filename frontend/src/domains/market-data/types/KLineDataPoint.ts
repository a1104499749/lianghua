/**
 * KLineDataPoint - K line raw data point from backend.
 *
 * Aligned with backend v2 API response (domains/market_data/entities.py::KLine).
 * The `time_key` field is polymorphic:
 *   - Daily/Weekly/Monthly: "YYYY-MM-DD" (string, length 10)
 *   - Intraday: "YYYY-MM-DDTHH:MM:SS" (string, length 19)
 *   - Numeric: Unix timestamp (seconds)
 *
 * Engine layer (`engine/`) is the only place that knows how to convert
 * `time_key` to lightweight-charts' `Time` type via toLwcTime().
 */

export interface KLineDataPoint {
  /** Polymorphic time key — see file docstring */
  time_key: string | number;

  /** Open price */
  open: number;

  /** High price */
  high: number;

  /** Low price */
  low: number;

  /** Close price */
  close: number;

  /** Trading volume (shares or lots depending on market) */
  volume: number;

  /** Turnover (currency value), optional */
  turnover?: number;
}
