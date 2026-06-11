/**
 * ChartTypeAdapter — Core adapter interface for chart type abstraction.
 *
 * Every chart type (candlestick, line, heikin-ashi, hollow candle, OHLC bar,
 * area, timeshare) implements this interface and self-registers with
 * ChartTypeRegistry in its constructor.
 *
 * T01: 基础架构 — Adapter 注册表 + MarketConfig + 类型扩展
 * TODO: T02 面板重构后接入渲染层
 */

import type {
  IChartApi,
  ISeriesApi,
  SeriesType,
  DeepPartial,
  ChartOptions,
} from 'lightweight-charts';
import type { KLineDataPoint } from '@/types/kline';
import type { ChartTypeVariant } from '@/types/common';
import type { IndicatorType } from '@/types/indicator';

/**
 * IndicatorCompatibility 决定图表类型可叠加哪些类型的指标。
 * - 'full': 支持 overlay 和 independent 指标
 * - 'overlay_only': 仅支持 overlay 指标（如分时图）
 * - 'none': 不支持任何指标叠加
 */
export type IndicatorCompatibility = 'full' | 'overlay_only' | 'none';

/**
 * 图表类型适配器接口。
 *
 * @template T transform() 输出的数据类型（通常为 CandlestickData 或 LineData）
 */
export interface ChartTypeAdapter<T = unknown> {
  /** 适配器唯一标识，对应 ChartTypeVariant */
  id: ChartTypeVariant;

  /** 显示用中文名称 */
  label: string;

  /**
   * 将原始 K 线数据转换为该图表类型所需的格式。
   * 纯函数，不依赖外部状态。
   */
  transform(data: KLineDataPoint[]): T[];

  /**
   * 在给定 chart 实例上创建主 series 并设置数据。
   * 返回创建的 series 实例（不管理生命周期）。
   */
  createSeries(chart: IChartApi, data: T[]): ISeriesApi<SeriesType>;

  /**
   * 更新已有 series 的数据（用于运行时切换图表类型）。
   * 如果 adapter 的 updateStrategy 需要替换 series，可忽略此方法。
   */
  updateSeries?(series: ISeriesApi<SeriesType>, data: T[]): void;

  /** 指标兼容性级别 */
  indicatorCompatibility: IndicatorCompatibility;

  /** 是否显示成交量柱状图 */
  showVolume: boolean;

  /** 图表选项覆盖（传入 createChart 的第二个参数） */
  chartOptionsOverrides?: DeepPartial<ChartOptions>;

  /** 是否支持叠加其他股票的对比线 */
  supportsOverlayStocks: boolean;
}
