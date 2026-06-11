/**
 * Chart panel system types.
 * Defines interfaces for multi-panel layout, cross-panel sync, and indicator rendering.
 */

import type { IChartApi, ISeriesApi, SeriesType, Time } from 'lightweight-charts';
import type { IndicatorCalcResult } from '@/types/indicator';

/** Panel configuration */
export interface PanelConfig {
  id: string;
  type: 'main' | 'sub';
  indicatorId?: string;
  height: number;
  minHeight: number;
}

/** T02: Panel data passed to PanelContainer for rendering */
export interface PanelEntry {
  id: string;
  type: 'main' | 'sub';
  defaultHeight: number;
  minHeight?: number;
  content: React.ReactNode;
}

/** Registered chart in CanvasSyncManager */
export interface RegisteredChart {
  id: string;
  chart: IChartApi;
  mainSeries?: ISeriesApi<SeriesType>;
  cleanup: () => void;
  /** Data query function: given time, return the corresponding price on this chart */
  getPriceAtTime?: (time: Time) => number | null;
}

/** Crosshair sync data */
export interface CrosshairData {
  time: Time | null;
  point: { x: number; y: number } | null;
  seriesData: Map<string, number>;
}

/** Indicator render configuration */
export interface IndicatorRenderConfig {
  indicatorId: string;
  colors: string[];
  lineWidth?: number;
  lineStyle?: 'solid' | 'dashed' | 'dotted';
}

/** Normalized indicator data for rendering */
export interface NormalizedIndicatorPoint {
  time: Time;
  values: Record<string, number>;
}

/** Sub-panel data format */
export interface SubPanelData {
  indicatorId: string;
  label: string;
  result: IndicatorCalcResult;
  height: number;
}

/**
 * Chart panel ref — exposed via React.forwardRef from chart panel components.
 * Allows parent components to control crosshair and access the underlying chart API.
 */
export interface ChartPanelRef {
  setCrosshairTime(time: string): void;
  getChart(): IChartApi | null;
}

/**
 * Indicator calculation result for rendering on a sub-panel.
 */
export interface IndicatorResult {
  id: string;
  type: 'overlay' | 'independent';
  data: { time: string; value: number }[];
  params?: Record<string, number>;
}
