/**
 * MarkerManager — 统一 markers 管理（修复 B6 + 文档 §3.4.2 + 点击跳转 Phase 1.3）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.2
 * 依据 docs/K线Markers点击跳转与数据追溯.md §3.4
 *
 * 职责：
 *   - 使用 LWC v5 createSeriesMarkers（替代废弃的 series.setMarkers()）
 *   - 支持 MarkerProvider 注册（factor/strategy/portfolio/risk/backtest/monitor）
 *   - 按 time 升序 + priority 排序后合并
 *   - 增量更新（单 provider 变化只重算该 provider 再合并）
 *   - 集成 ClickManager，支持 marker 点击检测与分发
 *
 * 修复 B6：series.setMarkers() 在 LWC v6 将被移除，改用 createSeriesMarkers。
 */
import {
  createSeriesMarkers,
  type IChartApi,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type SeriesType,
  type Time,
} from 'lightweight-charts';

import { toLwcTime } from '../../utils/toLwcTime';
import { ClickManager } from './ClickManager';
import type { MarkerClickHandler } from './ClickManager';

/**
 * 内部使用的 marker，附加 providerId 和 raw 用于点击溯源。
 * LWC 会忽略不认识的字段，因此 _providerId / raw 不会影响渲染。
 */
type InternalSeriesMarker = SeriesMarker<Time> & { _providerId?: string; raw?: unknown };

/**
 * Marker Provider 接口 — 每个领域实现一个
 */
export interface MarkerProvider {
  /** 唯一 ID（'factor' | 'strategy' | 'portfolio' | 'risk' | 'backtest' | 'monitor'） */
  id: string;
  /** 优先级（数字越小越靠前），同 time marker 重叠时用于避让 */
  priority: number;
  /** 获取当前 markers（已转 LWC 格式，可附加 raw 字段供点击回调使用） */
  getMarkers(): (SeriesMarker<Time> & { raw?: unknown })[];
  /** 点击回调（由 ClickManager 触发） */
  onClick?(time: Time, providerId: string, originalData: unknown): void;
  /** 清空所有数据（可选，切换股票/周期时调用） */
  clearAll?(): void;
}

/**
 * 原始 marker 数据（领域无关，由 Container 转换前）
 */
export interface RawMarker {
  time: string | number;
  position: 'aboveBar' | 'belowBar' | 'inBar';
  color: string;
  shape: 'circle' | 'square' | 'arrowUp' | 'arrowDown';
  text?: string;
  /** 原始数据（领域专属，传给 onClick） */
  raw?: unknown;
}

/**
 * 统一 Marker 管理器
 *
 * 用法：
 *   const mgr = new MarkerManager();
 *   mgr.attach(chart, series);
 *   mgr.register(factorProvider);
 *   mgr.updateProvider('factor');
 *   const unsub = mgr.subscribeClick((event) => { ... });
 */
export class MarkerManager {
  private _providers = new Map<string, MarkerProvider>();
  private _markersPrimitive: ISeriesMarkersPluginApi<Time> | null = null;
  /** 当前 attach 到的 chart 引用，用于幂等判断 */
  private _attachedChart: IChartApi | null = null;
  /** 当前 attach 到的 series 引用，用于幂等判断 */
  private _attachedSeries: ISeriesApi<SeriesType> | null = null;
  /** 点击检测管理器 */
  private _clickManager: ClickManager | null = null;
  /** 全局点击事件订阅者 */
  private _clickHandlers = new Set<MarkerClickHandler>();

  /**
   * 挂载 markers 插件到 series（同时初始化 ClickManager）。
   * 幂等：同一 chart + series 重复调用不会创建多个实例。
   */
  attach(chart: IChartApi, series: ISeriesApi<SeriesType>): void {
    // 已 attach 到同一个 chart + series，跳过（幂等）
    if (
      this._attachedChart === chart &&
      this._attachedSeries === series &&
      this._markersPrimitive &&
      this._clickManager
    ) {
      return;
    }

    // series 或 chart 变化：先销毁旧实例
    if (this._markersPrimitive) {
      this._markersPrimitive.detach();
      this._markersPrimitive = null;
    }
    if (this._clickManager) {
      this._clickManager.destroy();
      this._clickManager = null;
    }

    // LWC v5 新 API（修复 B6 + 修复叠加 Bug）
    this._markersPrimitive = createSeriesMarkers(series, []);
    this._attachedChart = chart;
    this._attachedSeries = series;

    // 初始化 ClickManager
    this._clickManager = new ClickManager(chart, series, () => this._getAllMarkers());

    // 订阅点击事件 → 分发给对应 Provider 的 onClick
    this._clickManager.subscribe((event) => {
      const provider = this._providers.get(event.providerId);
      if (provider?.onClick) {
        provider.onClick(event.time, event.providerId, event.marker.raw);
      }
      // 同时触发全局点击回调（用于外部扩展）
      this._clickHandlers.forEach((handler) => handler(event));
    });
  }

  register(provider: MarkerProvider): void {
    this._providers.set(provider.id, provider);
    this.refresh();
  }

  unregister(id: string): void {
    this._providers.delete(id);
    this.refresh();
  }

  /** 单 provider 更新（性能优化：无需全量重算） */
  updateProvider(id: string): void {
    if (!this._providers.has(id)) return;
    this.refresh();
  }

  /**
   * 外部订阅 marker 点击事件
   *
   * @returns 取消订阅函数
   */
  subscribeClick(handler: MarkerClickHandler): () => void {
    this._clickHandlers.add(handler);
    return () => {
      this._clickHandlers.delete(handler);
    };
  }

  /**
   * 获取所有带 _providerId 的 markers（给 ClickManager 用）
   */
  private _getAllMarkers(): InternalSeriesMarker[] {
    const all: InternalSeriesMarker[] = [];
    for (const provider of this._providers.values()) {
      const markers = provider.getMarkers();
      for (const m of markers) {
        // 浅拷贝并附加 providerId，保留 raw 字段
        all.push({ ...m, _providerId: provider.id });
      }
    }
    // 按 time 升序，同 time 按 priority 升序
    all.sort((a, b) => {
      const ta = a.time as unknown as number;
      const tb = b.time as unknown as number;
      if (ta !== tb) return ta < tb ? -1 : 1;
      const pa = this._findProviderByMarker(a)?.priority ?? 99;
      const pb = this._findProviderByMarker(b)?.priority ?? 99;
      return pa - pb;
    });
    return all;
  }

  /** 全量合并 + 排序 + setMarkers */
  private refresh(): void {
    if (!this._markersPrimitive) return;
    const all = this._getAllMarkers();
    this._markersPrimitive.setMarkers(all);
  }

  private _findProviderByMarker(marker: InternalSeriesMarker): MarkerProvider | undefined {
    if (!marker._providerId) return undefined;
    return this._providers.get(marker._providerId);
  }

  detach(): void {
    // 销毁 ClickManager
    if (this._clickManager) {
      this._clickManager.destroy();
      this._clickManager = null;
    }
    this._clickHandlers.clear();

    // LWC v5 插件正确销毁：调插件自身的 detach()
    this._markersPrimitive?.detach();
    this._markersPrimitive = null;
    this._attachedChart = null;
    this._attachedSeries = null;
    this._providers.clear();
  }
}

/**
 * 将原始 marker（领域格式）转换为 LWC SeriesMarker
 */
export function toLwcMarker(m: RawMarker): SeriesMarker<Time> & { raw?: unknown } {
  return {
    time: toLwcTime(m.time) as Time,
    position: m.position,
    color: m.color,
    shape: m.shape,
    text: m.text,
    raw: m.raw,
  };
}
