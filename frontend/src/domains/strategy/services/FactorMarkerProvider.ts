/**
 * FactorMarkerProvider — 因子评分 → K 线 markers 适配器
 *
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §7 因子系统
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §3.4.2 MarkerManager
 * 依据 docs/K线Markers点击跳转与数据追溯.md §Phase 1.3
 *
 * 职责：
 *   - 实现 MarkerProvider 接口，将 FactorScorePoint[] 转为 LWC SeriesMarker[]
 *   - 评分阈值：|score| >= 5 才显示 marker（避免噪声）
 *     · score >= 5  → belowBar + arrowUp + 绿色（看多）
 *     · score <= -5 → aboveBar + arrowDown + 红色（看空）
 *   - 中性评分（|score| < 5）不显示 marker
 *   - marker 附加 raw 字段（score, direction, time_key）供点击回调使用
 *
 * 该 Provider 由 KLineChartContainer 实例化并注册到 MarkerManager。
 */

import type { MarkerProvider } from '@domains/market-data';
import { toLwcTime } from '@domains/market-data/utils/toLwcTime';
import type { SeriesMarker, Time } from 'lightweight-charts';
import { useGlobalStore } from '@shared/store/useGlobalStore';
import type { FactorScorePoint } from '../types';

/** 显示阈值：|score| >= 阈值才显示 marker */
const SCORE_THRESHOLD = 5;

/** 因子评分 marker 颜色（与 MARKER_SOURCE_CONFIG.factor 一致） */
const COLOR_BULLISH = '#22c55e'; // 看多：绿
const COLOR_BEARISH = '#ef4444'; // 看空：红

/**
 * 将单个 FactorScorePoint 转换为 LWC SeriesMarker
 *
 * 附加 raw 字段，包含原始评分数据，供点击回调使用。
 *
 * @returns SeriesMarker 或 null（中性评分不显示）
 */
export function factorScoreToMarker(
  point: FactorScorePoint,
): (SeriesMarker<Time> & { raw: FactorScorePoint }) | null {
  const { score, time_key, direction } = point;

  // 中性评分不显示
  if (Math.abs(score) < SCORE_THRESHOLD) return null;

  const isBullish = score >= SCORE_THRESHOLD || direction === 'buy';
  const text = `${isBullish ? '↑' : '↓'}${score > 0 ? '+' : ''}${score.toFixed(1)}`;

  return {
    time: toLwcTime(time_key) as Time,
    position: isBullish ? 'belowBar' : 'aboveBar',
    color: isBullish ? COLOR_BULLISH : COLOR_BEARISH,
    shape: isBullish ? 'arrowUp' : 'arrowDown',
    text,
    raw: point,
  };
}

/**
 * 因子评分 MarkerProvider 实现
 *
 * 用法：
 *   const provider = new FactorMarkerProvider();
 *   provider.setScoreHistory(scoreHistory);
 *   markerManager.register(provider);
 *   // 评分更新后：
 *   provider.setScoreHistory(newHistory);
 *   markerManager.updateProvider('factor');
 */
export class FactorMarkerProvider implements MarkerProvider {
  readonly id = 'factor';
  readonly priority = 10; // 因子信号优先级较高（数字小靠前）
  private scoreHistory: FactorScorePoint[] = [];

  /** 更新评分历史（来自 useFactorScore hook 的 data.score_history） */
  setScoreHistory(history: FactorScorePoint[]): void {
    this.scoreHistory = history ?? [];
  }

  /** 返回当前 markers（已转 LWC 格式，已过滤中性评分，含 raw 数据） */
  getMarkers(): (SeriesMarker<Time> & { raw?: unknown })[] {
    const markers: (SeriesMarker<Time> & { raw?: unknown })[] = [];
    for (const point of this.scoreHistory) {
      const marker = factorScoreToMarker(point);
      if (marker) markers.push(marker);
    }
    return markers;
  }

  /**
   * 点击 marker 回调：切换到因子研究领域 + 通过 URL hash 传递时间上下文
   *
   * 设计依据：docs/K线Markers点击跳转与数据追溯.md §1.1
   * - 领域切换通过 useGlobalStore.setCurrentDomain（状态驱动，非 URL 路由）
   * - 时间上下文通过 URL hash 传递（不影响路由，目标页面可读取高亮）
   * - 不在 useGlobalStore 塞业务状态（合规）
   */
  onClick?(_time: Time, _providerId: string, originalData: unknown): void {
    const raw = originalData as FactorScorePoint;
    useGlobalStore.getState().setCurrentDomain('factor');
    // URL hash 传递上下文：目标页面读取后高亮对应时间点
    window.location.hash = `marker=time:${raw.time_key}`;
  }
}
