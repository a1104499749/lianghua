/**
 * IndicatorRenderer - Renders overlay indicator lines on lightweight-charts.
 * Extracted from KLineChart.tsx for separation of concerns.
 *
 * Handles creation, updating, and cleanup of LineSeries for overlay indicators
 * (MA, EMA, BOLL, SAR, VWAP, etc.) displayed on the main price chart.
 */

import {
  LineSeries,
  LineStyle,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type Time,
} from 'lightweight-charts';
import type { IndicatorLineSeries } from '../useIndicatorCalculation';
import { toLwcTime } from '@/utils/timeFormat';

/** Color palette for overlay indicator lines */
const OVERLAY_COLORS: Record<string, string[]> = {
  MA: ['#F59E0B', '#3B82F6', '#8B5CF6', '#EC4899', '#10B981', '#EF4444', '#06B6D4', '#F97316'],
  EMA: ['#F59E0B', '#3B82F6', '#10B981', '#EC4899'],
  BOLL: ['#3B82F6', '#F59E0B', '#EF4444'],
  SAR: ['#8B5CF6'],
  VWAP: ['#06B6D4'],
};

/** Default color if indicator type is not in the palette */
const DEFAULT_COLOR = '#3B82F6';

/**
 * Map of indicator ID prefix → color array.
 * Used to resolve colors for line series that come from the calculator
 * with pre-assigned colors (the calculator already assigns colors).
 * This class preserves those colors from the IndicatorLineSeries objects.
 */
const LINE_STYLE_SOLID = LineStyle.Solid;

/**
 * Static helper class for rendering overlay indicator lines.
 *
 * Usage:
 *   const newMap = IndicatorRenderer.renderOverlayLines(chart, overlayLines, existingMap);
 */
export class IndicatorRenderer {
  /**
   * Render overlay indicator lines on the given chart.
   *
   * @param chart - The chart instance to render on.
   * @param overlayLines - Array of indicator line series to render.
   * @param existingSeriesMap - Map of existing series (id → ISeriesApi), mutated in place.
   * @returns The same map (mutated) with updated series references.
   */
  static renderOverlayLines(
    chart: IChartApi,
    overlayLines: IndicatorLineSeries[],
    existingSeriesMap: Map<string, ISeriesApi<'Line'>>,
  ): Map<string, ISeriesApi<'Line'>> {
    const activeIds = new Set<string>();

    for (const line of overlayLines) {
      activeIds.add(line.id);

      let series = existingSeriesMap.get(line.id);
      if (!series) {
        // Create new line series
        series = chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: 1,
          lineStyle: LINE_STYLE_SOLID,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: true,
        });
        existingSeriesMap.set(line.id, series);
      } else {
        // Update color if changed
        series.applyOptions({ color: line.color });
      }

      const lineData: LineData<Time>[] = line.data.map((p) => ({
        time: toLwcTime(p.time_key) as Time,
        value: p.value,
      }));
      series.setData(lineData);
    }

    // Remove inactive overlay series
    for (const [id, series] of existingSeriesMap) {
      if (!activeIds.has(id)) {
        try {
          chart.removeSeries(series);
        } catch {
          // Series may have already been removed
        }
        existingSeriesMap.delete(id);
      }
    }

    return existingSeriesMap;
  }

  /**
   * Resolve a color for a given indicator ID and line index.
   * Used when the calculator does not provide pre-assigned colors.
   *
   * @param indicatorId - The base indicator ID (e.g. 'MA', 'BOLL').
   * @param index - The zero-based index for multi-line indicators.
   * @returns A hex color string.
   */
  static resolveColor(indicatorId: string, index: number): string {
    const palette = OVERLAY_COLORS[indicatorId];
    if (palette && index < palette.length) {
      return palette[index];
    }
    return DEFAULT_COLOR;
  }
}

export default IndicatorRenderer;
