/**
 * CrosshairManager — 十字光标管理（增强版，支持多 pane）
 *
 * 依据 docs/K线中枢.md §3.6
 *
 * 职责：
 *   - 订阅 crosshair 移动事件（跨所有 pane）
 *   - series 注册表：注册/注销 indicator series
 *   - 提取 OHLCV + 所有指标值 → CrosshairDataPoint
 *   - 计算标签位置（含 pane 偏移）→ CrosshairLabelItem[]
 *   - pane 偏移量缓存 + 失效机制
 *   - requestAnimationFrame 节流，避免 60fps 以上触发
 *
 * 所有 series 必须通过 registerSeries 注册后才能在 crosshair 数据中被识别。
 * 主图 series 通过 setMainSeries 设置，用于提取 OHLCV。
 */
import type {
  IChartApi,
  ISeriesApi,
  MouseEventParams,
  SeriesType,
} from 'lightweight-charts';

import type {
  CrosshairDataPoint,
  CrosshairIndicatorValue,
  CrosshairLabelItem,
  CrosshairSubscriber,
} from '../types';

interface SeriesRegistration {
  series: ISeriesApi<SeriesType>;
  label: string;
  color: string;
  indicatorId: string;
}

interface CrosshairSeriesDatum {
  open?: number;
  high?: number;
  low?: number;
  close?: number;
  volume?: number;
  value?: number;
}

export class CrosshairManager {
  private _chart: IChartApi | null = null;
  private _containerEl: HTMLElement | null = null;
  private _mainSeries: ISeriesApi<SeriesType> | null = null;

  /** seriesId → 注册信息 */
  private _seriesRegistry: Map<string, SeriesRegistration> = new Map();

  /** 订阅者集合 */
  private _subscribers: Set<CrosshairSubscriber> = new Set();

  /** crosshair 回调引用（用于 unsubscribe） */
  private _crosshairCallback: ((param: MouseEventParams) => void) | null = null;

  /** RAF 节流 */
  private _rafId: number | null = null;
  private _pendingData: CrosshairDataPoint | null = null;
  private _pendingLabels: CrosshairLabelItem[] = [];
  private _pendingIsNull = false;

  /** pane 偏移量缓存：paneEl → 相对 chart 容器顶部的偏移量（px） */
  private _paneOffsetCache: Map<HTMLElement, number> = new Map();

  // ── 生命周期 ────────────────────────────────────────────────

  /**
   * 附加到 chart 实例。
   * @param chart - LWC chart 实例
   * @param containerEl - chart 容器元素（用于计算 pane 偏移量）
   */
  attach(chart: IChartApi, containerEl: HTMLElement): void {
    // 幂等：已 attach 到同一 chart 则跳过
    if (this._chart === chart && this._containerEl === containerEl) return;

    // 先 detach 旧实例
    if (this._chart) {
      this.detach();
    }

    this._chart = chart;
    this._containerEl = containerEl;
    this._paneOffsetCache.clear();

    this._crosshairCallback = (param: MouseEventParams) => {
      this._handleCrosshairMove(param);
    };

    chart.subscribeCrosshairMove(this._crosshairCallback);
  }

  detach(): void {
    // 取消 RAF
    if (this._rafId !== null) {
      cancelAnimationFrame(this._rafId);
      this._rafId = null;
    }

    // 取消订阅
    if (this._chart && this._crosshairCallback) {
      try {
        this._chart.unsubscribeCrosshairMove(this._crosshairCallback);
      } catch {
        // chart 已销毁时忽略
      }
    }

    this._chart = null;
    this._containerEl = null;
    this._mainSeries = null;
    this._crosshairCallback = null;
    this._seriesRegistry.clear();
    this._subscribers.clear();
    this._paneOffsetCache.clear();
    this._pendingData = null;
    this._pendingLabels = [];
  }

  // ── Series 注册 ─────────────────────────────────────────────

  /** 设置主图 series（用于提取 OHLCV 数据） */
  setMainSeries(series: ISeriesApi<SeriesType>): void {
    this._mainSeries = series;
  }

  /**
   * 注册 indicator series。
   * 注册后的 series 会出现在 crosshair 数据和标签中。
   */
  registerSeries(
    seriesId: string,
    series: ISeriesApi<SeriesType>,
    label: string,
    color: string,
    indicatorId: string,
  ): void {
    this._seriesRegistry.set(seriesId, { series, label, color, indicatorId });
  }

  /** 注销 indicator series */
  unregisterSeries(seriesId: string): void {
    this._seriesRegistry.delete(seriesId);
  }

  // ── 订阅 ────────────────────────────────────────────────────

  /**
   * 订阅 crosshair 变化。
   * @returns unsubscribe 函数
   */
  subscribe(callback: CrosshairSubscriber): () => void {
    this._subscribers.add(callback);
    return () => {
      this._subscribers.delete(callback);
    };
  }

  /** 失效 pane 偏移缓存（pane 数量/位置变化后调用） */
  invalidateOffsetCache(): void {
    this._paneOffsetCache.clear();
  }

  // ── 内部：crosshair 事件处理 ────────────────────────────────

  private _handleCrosshairMove(param: MouseEventParams): void {
    // 无 time 表示光标移出了图表
    if (!param.time) {
      this._pendingIsNull = true;
      this._pendingData = null;
      this._pendingLabels = [];
      this._scheduleEmit();
      return;
    }

    this._pendingIsNull = false;
    this._pendingData = this._extractCrosshairData(param);
    this._pendingLabels = this._buildLabelItems(param);
    this._scheduleEmit();
  }

  /** RAF 节流：合并多次 crosshair 事件到下一帧 */
  private _scheduleEmit(): void {
    if (this._rafId !== null) return;

    this._rafId = requestAnimationFrame(() => {
      this._rafId = null;

      if (this._subscribers.size === 0) return;

      if (this._pendingIsNull) {
        for (const cb of this._subscribers) {
          cb(null, []);
        }
      } else if (this._pendingData) {
        for (const cb of this._subscribers) {
          cb(this._pendingData, this._pendingLabels);
        }
      }
    });
  }

  // ── 内部：数据提取 ──────────────────────────────────────────

  /**
   * 从 param.seriesData 提取 OHLCV + 所有指标值。
   * 子图上悬停时 OHLCV 为 NaN。
   */
  private _extractCrosshairData(param: MouseEventParams): CrosshairDataPoint | null {
    if (!param.time || !param.seriesData) return null;

    const time_key = String(param.time);
    let open = NaN;
    let high = NaN;
    let low = NaN;
    let close = NaN;
    let volume = NaN;
    const indicators: CrosshairIndicatorValue[] = [];

    // 提取主图 OHLCV
    if (this._mainSeries) {
      const mainData = param.seriesData.get(
        this._mainSeries as ISeriesApi<SeriesType>,
      ) as CrosshairSeriesDatum | undefined;
      if (mainData && typeof mainData === 'object') {
        if (mainData.open !== undefined) open = mainData.open;
        if (mainData.high !== undefined) high = mainData.high;
        if (mainData.low !== undefined) low = mainData.low;
        if (mainData.close !== undefined) close = mainData.close;
        if (mainData.volume !== undefined) volume = mainData.volume;
      }
    }

    // 提取所有注册的 indicator 值
    for (const [, reg] of this._seriesRegistry.entries()) {
      const data = param.seriesData.get(reg.series) as CrosshairSeriesDatum | undefined;
      if (!data || typeof data !== 'object') continue;
      if (data.value === undefined || typeof data.value !== 'number') continue;

      indicators.push({
        indicatorId: reg.indicatorId,
        label: reg.label,
        value: data.value,
        color: reg.color,
      });
    }

    const result: CrosshairDataPoint = {
      time_key,
      open,
      high,
      low,
      close,
      volume,
      indicators,
    };

    // 光标位置
    if (param.point) {
      result.cursorPoint = { x: param.point.x, y: param.point.y };
    }

    // 可视范围（从主图 priceScale 获取）
    if (this._mainSeries) {
      try {
        const priceScale = this._mainSeries.priceScale();
        const range = priceScale.getVisibleRange();
        if (range) {
          result.visibleRange = { high: range.to, low: range.from };
        }
      } catch {
        // 忽略
      }
    }

    return result;
  }

  // ── 内部：标签位置计算 ──────────────────────────────────────

  /**
   * 计算所有指标线的交叉标签位置（含 pane 偏移）。
   * 遍历所有注册的 series，计算其在光标处的 y 坐标。
   */
  private _buildLabelItems(param: MouseEventParams): CrosshairLabelItem[] {
    const items: CrosshairLabelItem[] = [];
    if (!param.point || !param.seriesData || !this._containerEl) return items;

    const cursorX = param.point.x;
    const containerRect = this._containerEl.getBoundingClientRect();
    const chartTop = containerRect.top;

    for (const [seriesId, reg] of this._seriesRegistry.entries()) {
      const data = param.seriesData.get(reg.series) as CrosshairSeriesDatum | undefined;
      if (!data || typeof data !== 'object') continue;
      if (data.value === undefined || typeof data.value !== 'number') continue;

      try {
        const pane = reg.series.getPane();
        const paneEl = pane.getHTMLElement();
        if (!paneEl) continue;

        const paneOffsetY = this._getPaneOffset(paneEl, chartTop);
        const y = reg.series.priceToCoordinate(data.value);
        if (y === null) continue;

        const paneIndex = pane.paneIndex();

        items.push({
          indicatorId: reg.indicatorId,
          seriesId,
          label: reg.label,
          value: data.value,
          color: reg.color,
          x: cursorX,
          y: paneOffsetY + y,
          paneIndex,
        });
      } catch {
        // pane 或 priceToCoordinate 不可用时跳过
      }
    }

    return items;
  }

  // ── 内部：pane 偏移缓存 ─────────────────────────────────────

  /**
   * 获取 pane 相对 chart 容器顶部的偏移量。
   * 使用缓存避免每次都调用 getBoundingClientRect（重排开销）。
   * pane 数量/位置变化后需调用 invalidateOffsetCache()。
   */
  private _getPaneOffset(paneEl: HTMLElement, chartTop: number): number {
    const cached = this._paneOffsetCache.get(paneEl);
    if (cached !== undefined) return cached;

    const paneRect = paneEl.getBoundingClientRect();
    const offset = paneRect.top - chartTop;
    this._paneOffsetCache.set(paneEl, offset);
    return offset;
  }
}
