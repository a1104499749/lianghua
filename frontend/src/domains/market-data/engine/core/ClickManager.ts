/**
 * ClickManager — Marker 点击检测管理器
 *
 * 依据 docs/K线Markers点击跳转与数据追溯.md §3.3
 *
 * 职责：
 *   - 监听 chart 点击事件
 *   - 根据点击位置 + marker 数据，判断点击了哪个 marker
 *   - 分发给所有订阅者
 *
 * 设计原则：
 *   - 与 LWC v5 API 解耦，升级时只改这一层
 *   - 命中检测使用简化版 Y 坐标估算（精确版后续优化）
 *   - Provider 自治：ClickManager 只负责检测和分发，不关心点击后做什么
 */
import type {
  IChartApi,
  ISeriesApi,
  MouseEventParams,
  SeriesMarker,
  SeriesType,
  Time,
} from 'lightweight-charts';

/** 点击容差（像素） */
const MARKER_HIT_TOLERANCE = 6;

/** 带 providerId 的 marker 类型（ClickManager 内部使用） */
type MarkerWithProviderId = SeriesMarker<Time> & { _providerId?: string; raw?: unknown };

/**
 * Marker 点击事件
 */
export interface MarkerClickEvent {
  /** 点击时间 */
  time: Time;
  /** 所属 Provider 的 ID */
  providerId: string;
  /** 命中的 marker（含 _providerId 和 raw 数据） */
  marker: SeriesMarker<Time> & { _providerId?: string; raw?: unknown };
  /** 点击在 chart 容器内的像素坐标 */
  point: { x: number; y: number };
}

/** Marker 点击事件处理器 */
export type MarkerClickHandler = (event: MarkerClickEvent) => void;

/**
 * ClickManager — marker 点击检测与分发
 *
 * 用法：
 *   const cm = new ClickManager(chart, series, () => allMarkers);
 *   const unsub = cm.subscribe((event) => { ... });
 *   cm.destroy();
 */
export class ClickManager {
  private readonly _chart: IChartApi;
  private readonly _series: ISeriesApi<SeriesType>;
  private readonly _markerProvider: () => MarkerWithProviderId[];
  private readonly _handlers: Set<MarkerClickHandler> = new Set();
  private readonly _boundHandleClick: (param: MouseEventParams<Time>) => void;

  constructor(
    chart: IChartApi,
    series: ISeriesApi<SeriesType>,
    /** 获取当前所有 markers 的函数（由 MarkerManager 提供） */
    markerProvider: () => MarkerWithProviderId[],
  ) {
    this._chart = chart;
    this._series = series;
    this._markerProvider = markerProvider;

    // 绑定 this 上下文，保证 subscribe/unsubscribe 使用同一引用
    this._boundHandleClick = this._handleClick.bind(this);
    this._chart.subscribeClick(this._boundHandleClick);
  }

  /**
   * 订阅 marker 点击事件
   *
   * @returns 取消订阅函数
   */
  subscribe(handler: MarkerClickHandler): () => void {
    this._handlers.add(handler);
    return () => {
      this._handlers.delete(handler);
    };
  }

  /**
   * 获取关联的 series（供外部扩展使用，精确版 Y 坐标计算也会用到）
   */
  get series(): ISeriesApi<SeriesType> {
    return this._series;
  }

  /**
   * 销毁清理，取消 chart 点击订阅，清空所有 handler
   */
  destroy(): void {
    this._chart.unsubscribeClick(this._boundHandleClick);
    this._handlers.clear();
  }

  // ── 内部方法 ──

  /**
   * 处理 chart 点击事件
   */
  private _handleClick(param: MouseEventParams<Time>): void {
    if (!param.time || !param.point || !param.seriesData) return;

    // 从点击事件中获取主图 series 的 OHLC 数据
    const mainSeriesData = param.seriesData.get(this._series);

    const allMarkers = this._markerProvider();
    const hitMarkers = this._findHitMarkers(
      param.time, param.point.y, allMarkers, mainSeriesData);

    if (hitMarkers.length === 0) return;

    // 按 priority 排序，取优先级最高的
    const hit = hitMarkers[0];
    const event: MarkerClickEvent = {
      time: param.time,
      providerId: hit._providerId ?? 'unknown',
      marker: hit,
      point: param.point,
    };

    this._handlers.forEach((handler) => handler(event));
  }

  /**
   * 查找命中的 markers
   *
   * 算法：
   * 1. 筛选同时间的 markers
   * 2. 基于 K 线 OHLC 计算每个 marker 的 Y 坐标
   * 3. 判断点击 Y 是否在容差范围内
   */
  private _findHitMarkers(
    time: Time,
    clickY: number,
    markers: MarkerWithProviderId[],
    seriesData: unknown,
  ): MarkerWithProviderId[] {
    // 筛选同时间的 markers
    const sameTimeMarkers = markers.filter((m) => m.time === time);
    if (sameTimeMarkers.length === 0) return [];

    const hits: MarkerWithProviderId[] = [];

    for (const marker of sameTimeMarkers) {
      const markerY = this._calculateMarkerY(marker, seriesData);
      if (markerY === null) continue;
      if (Math.abs(clickY - markerY) <= MARKER_HIT_TOLERANCE) {
        hits.push(marker);
      }
    }

    return hits;
  }

  /**
   * 计算 marker 的 Y 坐标（基于 K 线 OHLC + priceToCoordinate）
   *
   * - aboveBar: K 线最高价上方 偏移
   * - belowBar: K 线最低价下方 偏移
   * - inBar: K 线收盘价位置
   *
   * @returns Y 坐标（像素），无法计算时返回 null
   */
  private _calculateMarkerY(marker: SeriesMarker<Time>, seriesData: unknown): number | null {
    if (!seriesData || typeof seriesData !== 'object') return null;

    const data = seriesData as { high?: number; low?: number; close?: number };
    let referencePrice: number | undefined;

    switch (marker.position) {
      case 'aboveBar':
        referencePrice = data.high;
        break;
      case 'belowBar':
        referencePrice = data.low;
        break;
      case 'inBar':
      default:
        referencePrice = data.close ?? data.high;
        break;
    }

    if (referencePrice === undefined || typeof referencePrice !== 'number') return null;

    const y = this._series.priceToCoordinate(referencePrice);
    if (y === null) return null;

    // LWC marker 图形相对于参考价格的像素偏移
    // aboveBar 在最高价上方约 10px，belowBar 在最低价下方约 10px
    // 这是估算值，实际值取决于 marker 形状和大小
    switch (marker.position) {
      case 'aboveBar':
        return y - 10;
      case 'belowBar':
        return y + 10;
      case 'inBar':
      default:
        return y;
    }
  }
}
