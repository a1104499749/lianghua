/**
 * StrategyMarkerProvider — 策略信号 → K 线 markers 适配器
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.2 MarkerManager
 *
 * 职责：
 *   - 实现 MarkerProvider 接口，将策略生成的 {date: 1|0|-1} 转为 LWC SeriesMarker[]
 *   - 1 → belowBar + arrowUp + 绿色（买入）
 *   - -1 → aboveBar + arrowDown + 红色（卖出）
 *   - 0 / 其他值不显示 marker
 *   - 支持多个策略同时叠加，每策略独立维护一份 signals
 */
import type { SeriesMarker, Time } from 'lightweight-charts';

import type { MarkerProvider } from '@domains/market-data';
import { toLwcTime } from '@domains/market-data/utils/toLwcTime';

/** 买入 marker 颜色（绿色） */
const COLOR_BUY = '#22c55e';
/** 卖出 marker 颜色（红色） */
const COLOR_SELL = '#ef4444';

/**
 * 策略信号 MarkerProvider 实现
 *
 * 用法：
 *   const provider = new StrategyMarkerProvider();
 *   provider.setSignals('ma_cross', signals);
 *   markerManager.register(provider);
 *   // 信号更新或移除：
 *   provider.setSignals('ma_cross', newSignals);
 *   provider.setSignals('rsi_reversal', null);
 *   markerManager.updateProvider('strategy');
 */
export class StrategyMarkerProvider implements MarkerProvider {
  readonly id = 'strategy';
  readonly priority = 20; // 策略信号优先级低于因子（避免重叠时因子更靠近 K 线）
  private signalsMap = new Map<string, Record<string, number>>();

  /**
   * 设置/更新/移除某个策略的信号
   *
   * @param name 策略名
   * @param signals {date: 1|0|-1} 字典；传 null 表示移除该策略的 overlay
   */
  setSignals(name: string, signals: Record<string, number> | null): void {
    if (signals && Object.keys(signals).length > 0) {
      this.signalsMap.set(name, signals);
    } else {
      this.signalsMap.delete(name);
    }
  }

  /** 返回当前所有叠加策略的 markers（已转 LWC 格式，已过滤非 1/-1 信号） */
  getMarkers(): SeriesMarker<Time>[] {
    const markers: SeriesMarker<Time>[] = [];
    for (const [name, signals] of this.signalsMap) {
      for (const [date, value] of Object.entries(signals)) {
        if (value !== 1 && value !== -1) continue;
        const isBuy = value === 1;
        markers.push({
          time: toLwcTime(date) as Time,
          position: isBuy ? 'belowBar' : 'aboveBar',
          color: isBuy ? COLOR_BUY : COLOR_SELL,
          shape: isBuy ? 'arrowUp' : 'arrowDown',
          text: name,
        });
      }
    }
    return markers;
  }

  /** 点击 marker 回调（暂未实现，预留接口） */
  onClick?(_time: Time, _providerId: string, _originalData: unknown): void;
}
