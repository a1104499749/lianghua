/**
 * TradeMarkerProvider — 交易 markers 适配器（V2 TradeMarker → MarkerProvider）
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.2
 *
 * 职责：
 *   - 将 V2 风格的 TradeMarker[] 包装为 MarkerProvider 接口
 *   - 用于 KLineChartEngine 内部，将 tradeMarkers prop 接入 MarkerManager
 *   - 后续 BFF 聚合 markers 也可通过此 Provider 接入
 *
 * 该 Provider 由 KLineChartEngine 内部实例化，不对外暴露。
 */
import type { SeriesMarker, Time } from 'lightweight-charts';

import type { MarkerProvider } from './MarkerManager';
import { toLwcTime } from '../../utils/toLwcTime';
import type { TradeMarker } from '../types';

/** 交易 marker 颜色（与 portfolio 领域一致） */
const COLOR_BUY = '#22c55e';
const COLOR_SELL = '#ef4444';

/**
 * 将单个 TradeMarker 转换为 LWC SeriesMarker
 *
 * 优先使用 marker 自身定义的 color/shape/position；未定义时按买卖方向使用默认样式。
 */
export function tradeMarkerToLwc(m: TradeMarker): SeriesMarker<Time> {
  const isBuy = m.side === 'BUY';
  return {
    time: toLwcTime(m.time) as Time,
    position: m.position ?? (isBuy ? 'belowBar' : 'aboveBar'),
    color: m.color ?? (isBuy ? COLOR_BUY : COLOR_SELL),
    shape: m.shape ?? (isBuy ? 'arrowUp' : 'arrowDown'),
    text: m.note ?? `${m.side} ${m.quantity}`,
  };
}

/**
 * 交易 markers Provider 实现
 *
 * 用法（KLineChartEngine 内部）：
 *   const provider = new TradeMarkerProvider();
 *   provider.setMarkers(tradeMarkers);
 *   markerManager.register(provider);
 */
export class TradeMarkerProvider implements MarkerProvider {
  readonly id = 'trade';
  readonly priority = 20; // 交易 markers 优先级低于因子信号
  private tradeMarkers: TradeMarker[] = [];

  /** 更新交易 markers */
  setMarkers(markers: TradeMarker[]): void {
    this.tradeMarkers = markers ?? [];
  }

  /** 返回当前 markers（已转 LWC 格式） */
  getMarkers(): SeriesMarker<Time>[] {
    return this.tradeMarkers.map(tradeMarkerToLwc);
  }

  /** 点击 marker 回调（暂未实现，预留接口） */
  onClick?(_time: Time, _providerId: string, _originalData: unknown): void;
}
