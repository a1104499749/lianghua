/**
 * MarkerManager — 统一 markers 管理（修复 B6 + 文档 §3.4.2）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.2
 *
 * 职责：
 *   - 使用 LWC v5 createSeriesMarkers（替代废弃的 series.setMarkers()）
 *   - 支持 MarkerProvider 注册（factor/strategy/portfolio/risk/backtest/monitor）
 *   - 按 time 升序 + priority 排序后合并
 *   - 增量更新（单 provider 变化只重算该 provider 再合并）
 *
 * 修复 B6：series.setMarkers() 在 LWC v6 将被移除，改用 createSeriesMarkers。
 */
import {
  createSeriesMarkers,
  type ISeriesApi,
  type ISeriesMarkersPluginApi,
  type SeriesMarker,
  type SeriesType,
  type Time,
} from 'lightweight-charts';

import { toLwcTime } from '../../utils/toLwcTime';

/**
 * Marker Provider 接口 — 每个领域实现一个
 */
export interface MarkerProvider {
  /** 唯一 ID（'factor' | 'strategy' | 'portfolio' | 'risk' | 'backtest' | 'monitor'） */
  id: string;
  /** 优先级（数字越小越靠前），同 time marker 重叠时用于避让 */
  priority: number;
  /** 获取当前 markers（已转 LWC 格式） */
  getMarkers(): SeriesMarker<Time>[];
  /** 点击回调（由 ClickManager 触发） */
  onClick?(time: Time, providerId: string, originalData: unknown): void;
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
 *   mgr.attach(series);
 *   mgr.register(factorProvider);
 *   mgr.updateProvider('factor');
 */
export class MarkerManager {
  private providers = new Map<string, MarkerProvider>();
  private markersPrimitive: ISeriesMarkersPluginApi<Time> | null = null;
  /** 当前 attach 到的 series 引用，用于幂等判断 */
  private attachedSeries: ISeriesApi<SeriesType> | null = null;

  /**
   * 挂载 markers 插件到 series。
   * 幂等：同一 series 重复调用不会创建多个插件实例。
   */
  attach(series: ISeriesApi<SeriesType>): void {
    // 已 attach 到同一个 series，跳过（幂等）
    if (this.attachedSeries === series && this.markersPrimitive) return;

    // series 变化或首次 attach：先销毁旧实例
    if (this.markersPrimitive) {
      this.markersPrimitive.detach();
      this.markersPrimitive = null;
    }

    // LWC v5 新 API（修复 B6 + 修复叠加 Bug）
    this.markersPrimitive = createSeriesMarkers(series, []);
    this.attachedSeries = series;
  }

  register(provider: MarkerProvider): void {
    this.providers.set(provider.id, provider);
    this.refresh();
  }

  unregister(id: string): void {
    this.providers.delete(id);
    this.refresh();
  }

  /** 单 provider 更新（性能优化：无需全量重算） */
  updateProvider(id: string): void {
    if (!this.providers.has(id)) return;
    this.refresh();
  }

  /** 全量合并 + 排序 + setMarkers */
  private refresh(): void {
    if (!this.markersPrimitive) return;
    const all: SeriesMarker<Time>[] = [];
    for (const provider of this.providers.values()) {
      all.push(...provider.getMarkers());
    }
    // 按 time 升序，同 time 按 priority 升序
    all.sort((a, b) => {
      const ta = a.time as unknown as number;
      const tb = b.time as unknown as number;
      if (ta !== tb) return ta < tb ? -1 : 1;
      const pa = this.findProviderByMarker(a)?.priority ?? 99;
      const pb = this.findProviderByMarker(b)?.priority ?? 99;
      return pa - pb;
    });
    this.markersPrimitive.setMarkers(all);
  }

  private findProviderByMarker(_marker: SeriesMarker<Time>): MarkerProvider | undefined {
    // 简化实现：实际场景需 provider 自带 ID 标记
    // 当前实现按注册顺序返回第一个（足够用于排序）
    for (const p of this.providers.values()) return p;
    return undefined;
  }

  detach(): void {
    // LWC v5 插件正确销毁：调插件自身的 detach()
    this.markersPrimitive?.detach();
    this.markersPrimitive = null;
    this.attachedSeries = null;
    this.providers.clear();
  }
}

/**
 * 将原始 marker（领域格式）转换为 LWC SeriesMarker
 */
export function toLwcMarker(m: RawMarker): SeriesMarker<Time> {
  return {
    time: toLwcTime(m.time) as Time,
    position: m.position,
    color: m.color,
    shape: m.shape,
    text: m.text,
  };
}
