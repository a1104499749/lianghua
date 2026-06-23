/**
 * K 线请求队列纯逻辑（便于单元测试）
 *
 * 此文件只包含无副作用的优先级/排序逻辑，Worker 与测试共用。
 *
 * 优先级规则（v2 — 频繁切换周期优化）：
 *   0: 当前活跃周期（用户正在看的周期，最高优先级）
 *   1: 当前股的日线（常用切换目标，次高优先级）
 *   2: 其他常用周期 / 其他股日线 / 其余所有周期
 */

import type { KLineQueueTask } from './klineFetchQueue.types';

export function isDayKline(klineType: string): boolean {
  return klineType === 'K_DAY';
}

/**
 * 计算任务优先级。
 *
 * @param activeCode - 当前活跃股票代码
 * @param activePeriod - 当前活跃周期（用户正在查看的周期）
 * @param code - 任务的股票代码
 * @param klineType - 任务的 K 线周期
 * @returns 优先级：0 最高，2 最低
 */
export function calcPriority(
  activeCode: string,
  activePeriod: string,
  code: string,
  klineType: string,
): 0 | 1 | 2 {
  // 当前股 + 当前周期：最高优先级（用户正在看的）
  if (code === activeCode && klineType === activePeriod) return 0;
  // 当前股的日线：次高优先级（常用切换目标）
  if (isDayKline(klineType) && code === activeCode) return 1;
  return 2;
}

export function sortQueue(queue: KLineQueueTask[]): KLineQueueTask[] {
  return queue.sort((a, b) => {
    if (a.priority !== b.priority) return a.priority - b.priority;
    return a.enqueuedAt - b.enqueuedAt;
  });
}
