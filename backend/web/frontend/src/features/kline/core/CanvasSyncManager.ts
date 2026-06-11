/**
 * CanvasSyncManager - Cross-panel synchronization for TradingView Lightweight Charts.
 *
 * Synchronizes crosshair position and visible time range across multiple chart instances.
 * Uses SEPARATE locks for crosshair and time-scale sync to prevent one from blocking
 * the other — this was the root cause of sub-charts not syncing their time axis with
 * the main chart.
 */

import type {
  IChartApi,
  ISeriesApi,
  SeriesType,
  Time,
  LogicalRange,
  MouseEventParams,
} from 'lightweight-charts';
import type { RegisteredChart } from '../types/chart';

/**
 * Manages cross-panel synchronization of crosshair and time scale.
 *
 * Usage:
 *   const sync = new CanvasSyncManager();
 *   sync.registerChart('main', chart);
 *   sync.setMainSeries('main', candleSeries);  // set later when series is ready
 *   sync.registerChart('macd', subChart, macdSeries);
 *   // ... later
 *   sync.destroy();
 */
export class CanvasSyncManager {
  /** Registered chart instances keyed by panel id */
  private _charts: Map<string, RegisteredChart> = new Map();

  /** Separate locks for crosshair and time-scale sync */
  private _crosshairSyncing = false;
  private _timeScaleSyncing = false;

  /** Tracks which chart initiated the current sync cycle */
  private _syncSource: string | null = null;

  /** Debounce timer for timeScale sync (16ms) */
  private _timeScaleDebounceTimer: ReturnType<typeof setTimeout> | null = null;

  /**
   * Register a chart for cross-panel synchronization.
   * Subscribes to crosshairMove and visibleLogicalRangeChange events.
   *
   * @param id - Unique panel identifier (e.g. 'main', 'macd-panel')
   * @param chart - TradingView chart API instance
   * @param mainSeries - Optional primary series (can be set later via setMainSeries)
   */
  registerChart(
    id: string,
    chart: IChartApi,
    mainSeries?: ISeriesApi<SeriesType>,
    getPriceAtTime?: (time: Time) => number | null,
  ): void {
    // If already registered, unregister first to avoid duplicate listeners
    if (this._charts.has(id)) {
      this.unregisterChart(id);
    }

    const cleanupFns: Array<() => void> = [];

    // ── Crosshair sync (uses its own lock) ──────────────────────────────
    const crosshairHandler = (param: MouseEventParams<Time>) => {
      if (this._crosshairSyncing) return;

      // mouseLeave — clear crosshair on all other charts
      if (param.time === undefined) {
        this._charts.forEach((entry, chartId) => {
          if (chartId === id) return;
          try { entry.chart.clearCrosshairPosition(); } catch { /* disposed */ }
        });
        return;
      }

      this._crosshairSyncing = true;
      this._syncSource = id;

      try {
        this._charts.forEach((entry, chartId) => {
          if (chartId === id) return;
          if (!entry.mainSeries) return; // skip if mainSeries not yet set
          try {
            // T4: Time-only crosshair sync — query target chart's own price
            let price: number | null = null;
            if (entry.getPriceAtTime) {
              price = entry.getPriceAtTime(param.time as Time);
            }
            if (price !== null) {
              entry.chart.setCrosshairPosition(price, param.time as Time, entry.mainSeries);
            } else {
              // Price not found for this time — clear crosshair on target
              entry.chart.clearCrosshairPosition();
            }
          } catch { /* disposed */ }
        });
      } finally {
        setTimeout(() => {
          this._crosshairSyncing = false;
          this._syncSource = null;
        }, 50);
      }
    };

    chart.subscribeCrosshairMove(crosshairHandler);
    cleanupFns.push(() => chart.unsubscribeCrosshairMove(crosshairHandler));

    // ── Time scale sync (uses its OWN lock — independent of crosshair) ──
    const timeScaleHandler = (logicalRange: LogicalRange | null) => {
      if (this._timeScaleSyncing) return;
      if (!logicalRange) return;

      // Debounce: cancel previous timer
      if (this._timeScaleDebounceTimer) {
        clearTimeout(this._timeScaleDebounceTimer);
      }

      // Set new timer (16ms debounce)
      this._timeScaleDebounceTimer = setTimeout(() => {
        this._timeScaleSyncing = true;
        this._syncSource = id;

        try {
          this._charts.forEach((entry, chartId) => {
            if (chartId === id) return;
            try {
              entry.chart.timeScale().setVisibleLogicalRange(logicalRange);
            } catch { /* disposed or invalid range */ }
          });
        } finally {
          setTimeout(() => {
            this._timeScaleSyncing = false;
            this._syncSource = null;
          }, 50);
        }
      }, 16);
    };

    chart.timeScale().subscribeVisibleLogicalRangeChange(timeScaleHandler);
    cleanupFns.push(() => {
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(timeScaleHandler);
    });

    this._charts.set(id, {
      id,
      chart,
      mainSeries,
      cleanup: () => { cleanupFns.forEach((fn) => fn()); },
      getPriceAtTime,
    });
  }

  /**
   * Set or update the price resolver for a registered chart.
   * Call this after data is loaded to enable accurate crosshair price sync.
   */
  setPriceResolver(id: string, resolver: (time: Time) => number | null): void {
    const entry = this._charts.get(id);
    if (entry) {
      entry.getPriceAtTime = resolver;
    }
  }

  /**
   * Set or update the main series for a registered chart.
   * Call this after the series is created (e.g., in a separate effect).
   */
  setMainSeries(id: string, series: ISeriesApi<SeriesType>): void {
    const entry = this._charts.get(id);
    if (entry) {
      entry.mainSeries = series;
    }
  }

  /**
   * Unregister a chart and clean up its event subscriptions.
   */
  unregisterChart(id: string): void {
    const entry = this._charts.get(id);
    if (!entry) return;
    entry.cleanup();
    this._charts.delete(id);
  }

  /**
   * Destroy all registrations and clean up all event subscriptions.
   */
  destroy(): void {
    this._charts.forEach((entry) => entry.cleanup());
    this._charts.clear();
    this._crosshairSyncing = false;
    this._timeScaleSyncing = false;
    this._syncSource = null;
    // Clear debounce timer
    if (this._timeScaleDebounceTimer) {
      clearTimeout(this._timeScaleDebounceTimer);
      this._timeScaleDebounceTimer = null;
    }
  }

  get size(): number { return this._charts.size; }
  has(id: string): boolean { return this._charts.has(id); }
  getRegisteredCount(): number { return this._charts.size; }
  get syncSource(): string | null { return this._syncSource; }

  /**
   * Get the visible logical range of a registered chart.
   * Returns null if the chart is not registered.
   */
  getVisibleLogicalRange(id: string): LogicalRange | null {
    const entry = this._charts.get(id);
    if (!entry) return null;
    try {
      return entry.chart.timeScale().getVisibleLogicalRange();
    } catch {
      return null;
    }
  }

  /**
   * Extract a numeric value from a series data point.
   */
  private _extractValue(dataPoint: Record<string, unknown> | object): number {
    if ('value' in dataPoint && typeof dataPoint.value === 'number') return dataPoint.value;
    if ('close' in dataPoint && typeof dataPoint.close === 'number') return dataPoint.close;
    return 0;
  }
}
