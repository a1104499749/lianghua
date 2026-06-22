/**
 * RealtimeTickAggregator — 实时 tick 合并服务（领域层）
 *
 * 职责：把 WebSocket 推送的最新报价合并进当前可见周期的最后一根 K 线，
 * 让最后一根蜡烛随推送实时跳动。
 *
 * 该逻辑原本散落在 KLineChartContainer（UI 层），现在下沉到 market-data domain，
 * 便于单元测试和复用。
 */
import type { KLineDataPoint, RealtimeTick } from '../types';

export class RealtimeTickAggregator {
  /**
   * 将最新 tick 合并到最后一根 K 线。
   *
   * 关键修复(v2.2.1)：
   * - QUOTE 推送的 volume 是当日累计成交量，不能直接累加。用 tick.volume - lastBar.volume
   *   得到自最后一根历史 K 线收盘以来的成交量增量。
   * - 直接用推送中的日内 high/low 更新最后一根 K 线 high/low，避免仅根据最新价推断。
   * - 若推送中缺少 high/low（如 TICKER），退化为用最新价比较。
   */
  merge(lastBar: KLineDataPoint, tick: RealtimeTick): KLineDataPoint {
    const price = tick.price;
    // QUOTE 的 volume 是累计量；TICKER 是单笔成交量，通常远小于 lastBar.volume。
    const isCumulative = tick.volume > lastBar.volume;
    const deltaVolume = isCumulative ? tick.volume - lastBar.volume : (tick.volume || 0);
    const deltaTurnover = isCumulative
      ? Math.max(0, (tick.turnover || 0) - (lastBar.turnover || 0))
      : (tick.turnover || 0);

    return {
      ...lastBar,
      high: Math.max(lastBar.high, tick.high_price || price),
      low: Math.min(lastBar.low, tick.low_price || price),
      close: price,
      volume: lastBar.volume + deltaVolume,
      turnover: (lastBar.turnover || 0) + deltaTurnover,
    };
  }
}

/** 默认聚合器单例（无状态，可安全复用） */
export const realtimeTickAggregator = new RealtimeTickAggregator();
