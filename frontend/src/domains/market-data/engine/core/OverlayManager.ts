/**
 * OverlayManager — 叠加线管理（MA/BOLL/因子值时序等）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.1
 *
 * 职责：
 *   - 管理主图上的 overlay line series（MA/BOLL/因子值等）
 *   - 两条通道：
 *       1. setLines() — 通用叠加线（因子时序等非指标数据）
 *       2. addOverlayIndicator() — 基于 IndicatorRegistry 的主图叠加指标（MA/EMA/BOLL/SAR/VWAP 等）
 *   - 增量更新（add/remove/update 单条线 / 单个指标）
 *   - 切换图表类型时清理旧 overlay
 *
 * 性能优化（v2 — 频繁切换周期优化）：
 *   - IndicatorCalcCache：多 dataKey LRU 缓存，跨周期切换命中缓存
 *   - 支持外部注入缓存实例，与 IndependentIndicatorManager 共享
 *   - KLineBars 转换缓存：N 个指标共享一次转换
 *   - 引用相等性检查：bars 引用不变时跳过重算
 *
 * 两条通道互不干扰，均可独立使用。
 */

import {
  LineSeries,
  type IChartApi,
  type ISeriesApi,
  type SeriesType,
  type Time,
} from 'lightweight-charts';

import { IndicatorCalcCache, IndicatorRegistry, extractSeries } from '../indicators';
import type { IndicatorDefinition } from '../indicators';
import type { KLineDataPoint } from '../../types';
import { toLwcTime } from '../../utils/toLwcTime';

export interface OverlayLineData {
  name: string;
  color: string;
  lineWidth?: number;
  data: Array<{ time: string | number; value: number }>;
}

interface OverlayLineEntry {
  series: ISeriesApi<'Line'>;
  color: string;
}

interface OverlayIndicatorState {
  /** seriesKey -> series 实例 */
  series: Map<string, ISeriesApi<'Line'>>;
  /** 当前参数 */
  params: number[];
}

export class OverlayManager {
  private _chart: IChartApi | null = null;

  // ── 通道 1：通用叠加线（setLines） ──
  private _lines = new Map<string, OverlayLineEntry>();

  // ── 通道 2：指标注册表叠加（addOverlayIndicator） ──
  private _overlayIndicators = new Map<string, OverlayIndicatorState>();
  private _bars: KLineDataPoint[] = [];
  private _dataKey = '';

  // ── 性能优化：指标计算缓存 ──
  private _calcCache: IndicatorCalcCache;

  /**
   * @param calcCache - 可选的外部缓存实例，用于与其他 Manager 共享
   *                   不传则创建独立实例
   */
  constructor(calcCache?: IndicatorCalcCache) {
    this._calcCache = calcCache ?? new IndicatorCalcCache();
  }

  // ── 生命周期 ────────────────────────────────────────────────

  attach(chart: IChartApi): void {
    // 幂等：已 attach 到同一 chart 则跳过
    if (this._chart === chart) return;

    // 先 detach 旧实例
    if (this._chart) {
      this.detach();
    }

    this._chart = chart;
  }

  detach(): void {
    if (this._chart) {
      // 清理通用叠加线
      for (const entry of this._lines.values()) {
        try {
          this._chart.removeSeries(entry.series);
        } catch {
          // chart 已销毁
        }
      }
      // 清理指标叠加
      for (const state of this._overlayIndicators.values()) {
        for (const series of state.series.values()) {
          try {
            this._chart?.removeSeries(series);
          } catch {
            // chart 已销毁
          }
        }
      }
    }
    this._lines.clear();
    this._overlayIndicators.clear();
    this._bars = [];
    this._dataKey = '';
    // 注意：不清空外部共享缓存的全部内容，只清当前 dataKey
    // 若缓存是共享的，detach 时不做全量 invalidate，由上层控制
    this._calcCache.invalidate(this._dataKey);
    this._chart = null;
  }

  // ── 通道 1：通用叠加线（保持原有 API） ─────────────────────

  /** 根据 series 实例反查指标名称（通用叠加线） */
  getSeriesName(series: ISeriesApi<SeriesType>): string | undefined {
    for (const [name, entry] of this._lines.entries()) {
      if (entry.series === series) return name;
    }
    return undefined;
  }

  /** 获取所有已注册的通用 overlay 线（用于 CrosshairManager 注册） */
  getAllLines(): Array<{ name: string; series: ISeriesApi<'Line'>; color: string }> {
    const result: Array<{ name: string; series: ISeriesApi<'Line'>; color: string }> = [];
    for (const [name, entry] of this._lines.entries()) {
      result.push({ name, series: entry.series, color: entry.color });
    }
    return result;
  }

  setLines(lines: OverlayLineData[]): void {
    if (!this._chart) return;
    // 增量更新：移除不再存在的线
    const newNames = new Set(lines.map((l) => l.name));
    for (const [name, entry] of this._lines.entries()) {
      if (!newNames.has(name)) {
        try {
          this._chart.removeSeries(entry.series);
        } catch {
          // series 已被 chart.remove() 清理
        }
        this._lines.delete(name);
      }
    }
    // 新增或更新
    for (const line of lines) {
      let entry = this._lines.get(line.name);
      if (!entry) {
        const series = this._chart.addSeries(LineSeries, {
          color: line.color,
          lineWidth: (line.lineWidth ?? 1) as 1,
        });
        entry = { series, color: line.color };
        this._lines.set(line.name, entry);
      } else {
        entry.series.applyOptions({
          color: line.color,
          lineWidth: (line.lineWidth ?? 1) as 1,
        });
        entry.color = line.color;
      }
      entry.series.setData(
        line.data.map((p) => ({ time: toLwcTime(p.time) as Time, value: p.value })),
      );
    }
  }

  // ── 通道 2：指标注册表叠加 ─────────────────────────────────

  /**
   * 设置基础 K 线数据（用于指标计算）。
   * 所有已启用的叠加指标会重新计算并更新数据。
   * 引用相同时跳过重算，避免无意义的全量指标计算。
   *
   * @param bars - 原始 K 线数据
   * @param dataKey - 数据分片标识（如 "SH.600000_K_DAY_NONE"），用于跨周期缓存
   */
  setBars(bars: KLineDataPoint[], dataKey?: string): void {
    const effectiveKey = dataKey ?? this._dataKey;
    this._dataKey = effectiveKey;

    if (this._bars === bars) return;
    this._bars = bars;

    // 数据变化：通知缓存更新当前 dataKey
    this._calcCache.setData(effectiveKey, bars);

    // 重新计算所有已启用的叠加指标（从缓存读取，未命中才计算）
    for (const [indicatorId, state] of this._overlayIndicators.entries()) {
      this._setIndicatorDataFromCache(indicatorId, state.params);
    }
  }

  /**
   * 添加主图叠加指标（从注册表）。
   * 幂等：重复调用只更新参数。
   * @param indicatorId - 指标 ID，如 'MA', 'EMA', 'BOLL'
   * @param params - 指标参数（可选，不传用默认）
   */
  addOverlayIndicator(indicatorId: string, params?: number[]): void {
    if (!this._chart) return;

    const definition = IndicatorRegistry.get(indicatorId);
    if (!definition) {
      console.warn(`OverlayManager: unknown indicator "${indicatorId}"`);
      return;
    }
    if (definition.category !== 'overlay') {
      console.warn(
        `OverlayManager: "${indicatorId}" is not an overlay indicator`,
      );
      return;
    }

    const effectiveParams = params ?? definition.defaultParams;

    // 已存在：只更新参数
    const existing = this._overlayIndicators.get(indicatorId);
    if (existing) {
      // 参数相同时跳过，避免重复设置数据
      const paramsEqual = this._paramsEqual(existing.params, effectiveParams);
      existing.params = [...effectiveParams];
      if (!paramsEqual) {
        this._setIndicatorDataFromCache(indicatorId, effectiveParams);
      }
      return;
    }

    // 新建：创建 series + 从缓存获取数据（未命中则计算）
    const seriesMap = this._createSeriesForIndicator(definition);
    this._overlayIndicators.set(indicatorId, {
      series: seriesMap,
      params: [...effectiveParams],
    });

    this._setIndicatorDataFromCache(indicatorId, effectiveParams);
  }

  /**
   * 移除主图叠加指标。
   * 幂等：移除不存在的指标不报错。
   * 注意：移除时不清空缓存，快速 re-add 时可直接复用。
   */
  removeOverlayIndicator(indicatorId: string): void {
    const state = this._overlayIndicators.get(indicatorId);
    if (!state) return;

    if (this._chart) {
      for (const series of state.series.values()) {
        try {
          this._chart.removeSeries(series);
        } catch {
          // series 已被清理
        }
      }
    }
    state.series.clear();
    this._overlayIndicators.delete(indicatorId);
    // 注意：不清空 _calcCache 中该指标的缓存，快速重开时可复用
  }

  /**
   * 更新叠加指标参数（重新计算 + 更新数据）。
   * 若指标未启用，则静默忽略。
   */
  updateOverlayParams(indicatorId: string, params: number[]): void {
    const state = this._overlayIndicators.get(indicatorId);
    if (!state) return;

    // 参数相同时跳过
    if (this._paramsEqual(state.params, params)) return;

    state.params = [...params];
    // 失效旧参数的缓存，然后从缓存获取新参数结果（未命中则计算）
    this._calcCache.invalidateIndicator(indicatorId, this._dataKey);
    this._setIndicatorDataFromCache(indicatorId, params);
  }

  /** 是否已启用指定叠加指标 */
  hasOverlayIndicator(indicatorId: string): boolean {
    return this._overlayIndicators.has(indicatorId);
  }

  /** 获取所有已启用的叠加指标 ID */
  getEnabledOverlayIndicators(): string[] {
    return Array.from(this._overlayIndicators.keys());
  }

  /** 获取叠加指标当前参数 */
  getOverlayIndicatorParams(indicatorId: string): number[] | undefined {
    return this._overlayIndicators.get(indicatorId)?.params;
  }

  /**
   * 获取所有叠加指标的 series（用于 CrosshairManager 注册）。
   * 返回格式与 getAllLines() 一致，便于统一处理。
   */
  getAllIndicatorSeries(): Array<{
    name: string;
    series: ISeriesApi<'Line'>;
    color: string;
    indicatorId: string;
  }> {
    const result: Array<{
      name: string;
      series: ISeriesApi<'Line'>;
      color: string;
      indicatorId: string;
    }> = [];

    for (const [indicatorId, state] of this._overlayIndicators.entries()) {
      const definition = IndicatorRegistry.get(indicatorId);
      if (!definition) continue;

      for (const config of definition.seriesConfig) {
        const series = state.series.get(config.key);
        if (!series) continue;
        result.push({
          name: config.label,
          series,
          color: config.color,
          indicatorId,
        });
      }
    }

    return result;
  }

  // ── 内部：指标 series 创建 ─────────────────────────────────

  /** 为叠加指标创建所有 line series */
  private _createSeriesForIndicator(
    definition: IndicatorDefinition,
  ): Map<string, ISeriesApi<'Line'>> {
    const seriesMap = new Map<string, ISeriesApi<'Line'>>();
    if (!this._chart) return seriesMap;

    for (const config of definition.seriesConfig) {
      const series = this._chart.addSeries(LineSeries, {
        color: config.color,
        lineWidth: 1 as 1,
      });
      seriesMap.set(config.key, series);
    }

    return seriesMap;
  }

  // ── 内部：指标计算与数据更新（带缓存） ─────────────────────

  /**
   * 从缓存获取指标计算结果并设置到各 series。
   * 缓存未命中时自动计算并写入缓存。
   */
  private _setIndicatorDataFromCache(indicatorId: string, params: number[]): void {
    const state = this._overlayIndicators.get(indicatorId);
    if (!state) return;

    const result = this._calcCache.getCalcResult(
      this._dataKey,
      indicatorId,
      params,
      this._bars,
    );
    if (result.length === 0) return;

    for (const [seriesKey, series] of state.series.entries()) {
      const points = extractSeries(result, seriesKey);
      if (points.length === 0) continue;

      const data = this._toLineSeriesData(points);
      series.setData(data);
    }
  }

  /** 将指标点数组转换为 LWC LineSeries 数据格式 */
  private _toLineSeriesData(
    points: Array<{ time: string | number; value: number }>,
  ): Array<{ time: Time; value: number }> {
    return points.map((p) => ({
      time: toLwcTime(p.time) as Time,
      value: p.value,
    }));
  }

  // ── 内部：工具函数 ─────────────────────────────────────────

  /** 比较两个参数数组是否相等 */
  private _paramsEqual(a: number[], b: number[]): boolean {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) {
      if (a[i] !== b[i]) return false;
    }
    return true;
  }
}
