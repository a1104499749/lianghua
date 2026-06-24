/**
 * IndependentIndicatorManager — 独立副图指标管理器
 *
 * 职责：
 *   - 管理独立副图指标（MACD / RSI / KDJ 等 12 个）
 *   - 根据启用的指标动态创建 / 销毁 pane（通过 PaneManager）
 *   - 在 pane 中创建 series 并渲染数据（从 IndicatorRegistry 获取定义 + 计算）
 *   - 将 series 注册到 CrosshairManager 以支持十字光标
 *   - 与 OverlayManager（主图叠加）形成对称结构
 *
 * 性能优化（v2 — 频繁切换周期优化）：
 *   - IndicatorCalcCache：多 dataKey LRU 缓存，跨周期切换命中缓存
 *   - 支持外部注入缓存实例，与 OverlayManager 共享
 *   - KLineBars 转换缓存：N 个指标共享一次转换
 *   - 参数相等性检查：参数不变时跳过数据更新
 *   - 批量操作：applyConfig 一次性处理多个指标的增删改
 *
 * Pane 布局（从上到下）：
 *   - Pane 0：主图（K 线 + 成交量 overlay）
 *   - Pane 1, 2, 3, ...：独立指标（按添加顺序排列）
 *
 * 幂等性：
 *   - addIndicator 重复调用只更新参数，不重复创建
 *   - removeIndicator 移除不存在的指标不报错
 */

import {
  HistogramSeries,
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
import type { CrosshairManager } from './CrosshairManager';
import type { PaneManager } from './PaneManager';

interface IndicatorState {
  /** 指标所在 pane 的索引 */
  paneIndex: number;
  /** seriesKey -> series 实例 */
  series: Map<string, ISeriesApi<SeriesType>>;
  /** 当前参数 */
  params: number[];
  /** pane 高度 */
  paneHeight: number;
}

const DEFAULT_PANE_HEIGHT = 100;

export class IndependentIndicatorManager {
  private _chart: IChartApi | null = null;
  private _paneManager: PaneManager | null = null;
  private _crosshairManager: CrosshairManager | null = null;

  /** indicatorId -> 状态 */
  private _indicators: Map<string, IndicatorState> = new Map();

  /** 基础 K 线数据（指标计算的数据源） */
  private _bars: KLineDataPoint[] = [];
  private _dataKey = '';

  /** 默认副图高度（新增副图时使用，可动态修改） */
  private _defaultPaneHeight: number = DEFAULT_PANE_HEIGHT;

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

  /**
   * 附加到 chart。
   * @param chart - LWC chart 实例
   * @param paneManager - PaneManager 实例（用于管理 pane）
   * @param crosshairManager - CrosshairManager 实例（用于注册 series）
   */
  attach(
    chart: IChartApi,
    paneManager: PaneManager,
    crosshairManager: CrosshairManager,
  ): void {
    // 幂等：已 attach 到同一 chart 则跳过
    if (
      this._chart === chart &&
      this._paneManager === paneManager &&
      this._crosshairManager === crosshairManager
    ) {
      return;
    }

    // 先 detach 旧实例
    if (this._chart) {
      this.detach();
    }

    this._chart = chart;
    this._paneManager = paneManager;
    this._crosshairManager = crosshairManager;
  }

  detach(): void {
    // 销毁所有指标（从后往前，避免索引错位）
    const ids = Array.from(this._indicators.keys());
    for (let i = ids.length - 1; i >= 0; i--) {
      this._removeIndicatorInternal(ids[i]!);
    }
    this._indicators.clear();
    // 注意：只清当前 dataKey 的缓存，不清空整个共享缓存
    this._calcCache.invalidate(this._dataKey);
    this._chart = null;
    this._paneManager = null;
    this._crosshairManager = null;
    this._bars = [];
    this._dataKey = '';
  }

  // ── 数据 ────────────────────────────────────────────────────

  /**
   * 设置默认副图高度。
   * 会更新所有现有副图的高度，并影响后续新增的副图。
   */
  setDefaultPaneHeight(height: number): void {
    if (this._defaultPaneHeight === height) return;
    this._defaultPaneHeight = height;

    // 更新所有现有副图的高度
    if (this._paneManager) {
      for (const [, state] of this._indicators) {
        if (state.paneHeight !== height) {
          state.paneHeight = height;
          this._paneManager.setPaneHeight(state.paneIndex, height);
        }
      }
    }
  }

  /**
   * 设置基础 K 线数据（指标计算的数据源）。
   * 所有已启用的指标会重新计算并更新数据。
   * 引用相同时跳过重算，避免无意义的全量指标计算。
   *
   * @param bars - 原始 K 线数据
   * @param dataKey - 数据分片标识（如 "SH.600000_K_DAY_NONE"），用于跨周期缓存
   */
  setData(bars: KLineDataPoint[], dataKey?: string): void {
    const effectiveKey = dataKey ?? this._dataKey;
    this._dataKey = effectiveKey;

    if (this._bars === bars) return;
    this._bars = bars;

    // 数据变化：通知缓存更新当前 dataKey
    this._calcCache.setData(effectiveKey, bars);

    // 重新计算所有已启用指标（从缓存读取，未命中才计算）
    for (const [indicatorId, state] of this._indicators.entries()) {
      this._setDataFromCache(indicatorId, state.params);
    }
  }

  // ── 增删改查 ────────────────────────────────────────────────

  /**
   * 启用一个独立指标（创建 pane + series + 计算数据）。
   * 幂等：重复调用只更新参数，不重复创建。
   * @param indicatorId - 指标 ID，如 'MACD', 'RSI'
   * @param params - 指标参数（可选，不传用默认）
   * @param paneHeight - pane 高度（可选，默认 100px）
   */
  addIndicator(
    indicatorId: string,
    params?: number[],
    paneHeight?: number,
  ): void {
    if (!this._chart || !this._paneManager || !this._crosshairManager) return;

    const definition = IndicatorRegistry.get(indicatorId);
    if (!definition) {
      console.warn(`IndependentIndicatorManager: unknown indicator "${indicatorId}"`);
      return;
    }
    if (definition.category !== 'independent') {
      console.warn(
        `IndependentIndicatorManager: "${indicatorId}" is not an independent indicator`,
      );
      return;
    }

    const effectiveParams = params ?? definition.defaultParams;
    const effectiveHeight = paneHeight ?? this._defaultPaneHeight;

    // 已存在：只更新参数 + 高度
    const existing = this._indicators.get(indicatorId);
    if (existing) {
      const paramsEqual = this._paramsEqual(existing.params, effectiveParams);
      existing.params = [...effectiveParams];
      if (existing.paneHeight !== effectiveHeight) {
        existing.paneHeight = effectiveHeight;
        this._paneManager.setPaneHeight(existing.paneIndex, effectiveHeight);
      }
      if (!paramsEqual) {
        this._calcCache.invalidateIndicator(indicatorId, this._dataKey);
        this._setDataFromCache(indicatorId, effectiveParams);
      }
      return;
    }

    // 新建：创建 pane + series + 从缓存获取数据 + 注册 crosshair
    const paneIndex = this._createIndicatorPane(indicatorId, effectiveHeight);
    const series = this._createSeriesForIndicator(
      indicatorId,
      paneIndex,
      definition,
    );

    this._indicators.set(indicatorId, {
      paneIndex,
      series,
      params: [...effectiveParams],
      paneHeight: effectiveHeight,
    });

    this._setDataFromCache(indicatorId, effectiveParams);
    this._registerSeriesToCrosshair(indicatorId);
  }

  /**
   * 移除一个独立指标（注销 crosshair + 销毁 series + 移除 pane）。
   * 幂等：移除不存在的指标不报错。
   * 注意：移除时不清空缓存，快速 re-add 时可直接复用。
   */
  removeIndicator(indicatorId: string): void {
    if (!this._indicators.has(indicatorId)) return;
    this._removeIndicatorInternal(indicatorId);
  }

  /**
   * 批量应用指标配置（增量更新）。
   * 一次性处理所有指标的增/删/改，减少多次 layout。
   *
   * @param configs - 目标配置列表（所有应启用的指标）
   * @returns 实际发生的变化统计
   */
  applyConfig(
    configs: Array<{ type: string; params: number[]; enabled: boolean }>,
  ): { added: number; removed: number; updated: number } {
    if (!this._chart || !this._paneManager || !this._crosshairManager) {
      return { added: 0, removed: 0, updated: 0 };
    }

    const targetEnabled = new Map<string, number[]>();
    for (const cfg of configs) {
      const def = IndicatorRegistry.get(cfg.type);
      if (def && def.category === 'independent' && cfg.enabled) {
        targetEnabled.set(cfg.type, cfg.params);
      }
    }

    let added = 0;
    let removed = 0;
    let updated = 0;

    // 1. 移除不再启用的指标（从后往前，避免索引错位）
    const currentIds = Array.from(this._indicators.keys());
    for (let i = currentIds.length - 1; i >= 0; i--) {
      const id = currentIds[i]!;
      if (!targetEnabled.has(id)) {
        this._removeIndicatorInternal(id);
        removed++;
      }
    }

    // 2. 新增或更新指标（按 target 顺序）
    for (const [id, params] of targetEnabled.entries()) {
      const existing = this._indicators.get(id);
      if (existing) {
        // 参数变化时更新
        if (!this._paramsEqual(existing.params, params)) {
          existing.params = [...params];
          this._calcCache.invalidateIndicator(id, this._dataKey);
          this._setDataFromCache(id, params);
          updated++;
        }
      } else {
        // 新增指标
        const definition = IndicatorRegistry.get(id);
        if (!definition) continue;

        const paneIndex = this._createIndicatorPane(id, this._defaultPaneHeight);
        const series = this._createSeriesForIndicator(id, paneIndex, definition);
        this._indicators.set(id, {
          paneIndex,
          series,
          params: [...params],
          paneHeight: this._defaultPaneHeight,
        });
        this._setDataFromCache(id, params);
        this._registerSeriesToCrosshair(id);
        added++;
      }
    }

    return { added, removed, updated };
  }

  /**
   * 更新指标参数（重新计算 + 更新数据）。
   * 若指标未启用，则静默忽略。
   */
  updateParams(indicatorId: string, params: number[]): void {
    const state = this._indicators.get(indicatorId);
    if (!state) return;

    // 参数相同时跳过
    if (this._paramsEqual(state.params, params)) return;

    state.params = [...params];
    this._calcCache.invalidateIndicator(indicatorId, this._dataKey);
    this._setDataFromCache(indicatorId, params);
  }

  /** 获取所有已启用的指标 ID（按添加顺序） */
  getEnabledIndicators(): string[] {
    return Array.from(this._indicators.keys());
  }

  /** 是否已启用指定指标 */
  hasIndicator(indicatorId: string): boolean {
    return this._indicators.has(indicatorId);
  }

  /** 获取指标当前参数 */
  getParams(indicatorId: string): number[] | undefined {
    return this._indicators.get(indicatorId)?.params;
  }

  // ── 内部：Pane 管理 ─────────────────────────────────────────

  /**
   * 创建指标 pane。新 pane 追加到末尾。
   * @returns 新 pane 的索引
   */
  private _createIndicatorPane(
    _indicatorId: string,
    paneHeight?: number,
  ): number {
    if (!this._paneManager) return -1;

    // PaneManager.addPane 的 index 参数：
    //   0 = 主图之后第一个位置
    //   -1 或超出范围 = 追加到末尾
    // 我们总是追加到末尾
    const pane = this._paneManager.addPane(-1, {
      height: paneHeight,
      preserveEmptyPane: true,
    });

    return pane.paneIndex();
  }

  // ── 内部：Series 创建 ───────────────────────────────────────

  /**
   * 在指定 pane 中为指标创建所有 series。
   * 从 IndicatorRegistry 的 seriesConfig 获取类型和颜色。
   */
  private _createSeriesForIndicator(
    _indicatorId: string,
    paneIndex: number,
    definition: IndicatorDefinition,
  ): Map<string, ISeriesApi<SeriesType>> {
    const seriesMap = new Map<string, ISeriesApi<SeriesType>>();
    if (!this._chart || !this._paneManager) return seriesMap;

    const pane = this._paneManager.getPane(paneIndex);
    if (!pane) return seriesMap;

    for (const config of definition.seriesConfig) {
      let series: ISeriesApi<SeriesType>;

      if (config.type === 'histogram') {
        series = pane.addSeries(HistogramSeries, {
          color: config.color,
          priceFormat: { type: 'price' },
          priceLineVisible: false,
        });
      } else {
        // line
        series = pane.addSeries(LineSeries, {
          color: config.color,
          lineWidth: 1 as 1,
          priceFormat: { type: 'price' },
          priceLineVisible: false,
        });
      }

      seriesMap.set(config.key, series);
    }

    return seriesMap;
  }

  // ── 内部：计算与数据更新（带缓存） ──────────────────────────

  /**
   * 从缓存获取指标计算结果并设置到各 series。
   * 缓存未命中时自动计算并写入缓存。
   */
  private _setDataFromCache(indicatorId: string, params: number[]): void {
    const state = this._indicators.get(indicatorId);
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

      const data = this._toSeriesData(seriesKey, points);
      // 根据 series 类型调用 setData
      // LWC 中不同 series 类型的 setData 参数类型不同，但都是 {time, value, color?}[]
      // 使用类型断言绕过泛型约束
      (series as { setData: (d: unknown[]) => void }).setData(data);
    }
  }

  /** 将指标点数组转换为 LWC series 数据格式 */
  private _toSeriesData(
    _seriesKey: string,
    points: Array<{ time: string | number; value: number; color?: string }>,
  ): Array<{ time: Time; value: number; color?: string }> {
    return points.map((p) => ({
      time: toLwcTime(p.time) as Time,
      value: p.value,
      color: p.color,
    }));
  }

  // ── 内部：Crosshair 注册 ────────────────────────────────────

  /** 将指标的所有 series 注册到 CrosshairManager */
  private _registerSeriesToCrosshair(indicatorId: string): void {
    if (!this._crosshairManager) return;

    const state = this._indicators.get(indicatorId);
    if (!state) return;

    const definition = IndicatorRegistry.get(indicatorId);
    if (!definition) return;

    for (const config of definition.seriesConfig) {
      const series = state.series.get(config.key);
      if (!series) continue;

      const seriesId = `${indicatorId}_${config.key}`;
      this._crosshairManager.registerSeries(
        seriesId,
        series,
        config.label,
        config.color,
        indicatorId,
      );
    }

    // 指标 pane 数量变化，失效 offset 缓存
    this._crosshairManager.invalidateOffsetCache();
  }

  /** 从 CrosshairManager 注销指标的所有 series */
  private _unregisterSeriesFromCrosshair(indicatorId: string): void {
    if (!this._crosshairManager) return;

    const definition = IndicatorRegistry.get(indicatorId);
    if (!definition) return;

    for (const config of definition.seriesConfig) {
      const seriesId = `${indicatorId}_${config.key}`;
      this._crosshairManager.unregisterSeries(seriesId);
    }

    this._crosshairManager.invalidateOffsetCache();
  }

  // ── 内部：移除逻辑（共用） ──────────────────────────────────

  /** 内部移除：注销 crosshair + 销毁 series + 移除 pane + 更新索引 */
  private _removeIndicatorInternal(indicatorId: string): void {
    const state = this._indicators.get(indicatorId);
    if (!state) return;

    // 1. 注销 crosshair
    this._unregisterSeriesFromCrosshair(indicatorId);

    // 2. 销毁所有 series
    if (this._chart) {
      for (const series of state.series.values()) {
        try {
          this._chart.removeSeries(series);
        } catch {
          // chart 或 series 已销毁时忽略
        }
      }
    }
    state.series.clear();

    // 3. 移除 pane
    if (this._paneManager) {
      this._paneManager.removePane(state.paneIndex);
    }

    // 4. 从 map 中删除
    this._indicators.delete(indicatorId);

    // 5. 更新剩余指标的 paneIndex（移除后后面的 pane 会前移）
    this._syncPaneIndices();
    // 注意：不清空 _calcCache 中该指标的缓存，快速重开时可复用
  }

  /**
   * 同步所有指标的 paneIndex 与 PaneManager 实际状态。
   * 在移除 pane 后调用，确保内部索引与 LWC 一致。
   *
   * 策略：按添加顺序遍历，依次分配当前 pane 位置。
   * 假设：所有独立指标 pane 是连续的，从第一个非主图 pane 开始。
   */
  private _syncPaneIndices(): void {
    if (!this._paneManager) return;

    // 计算第一个独立指标 pane 的起始位置
    // 当前实现：所有子 pane 都是独立指标 pane（volume 在主图 pane 内）
    // 起始位置 = 1（pane 0 是主图）
    const startIndex = 1;

    const ids = Array.from(this._indicators.keys());
    for (let i = 0; i < ids.length; i++) {
      const state = this._indicators.get(ids[i]!);
      if (state) {
        state.paneIndex = startIndex + i;
      }
    }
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
