/**
 * K 线请求队列纯逻辑（便于单元测试）
 *
 * 此文件只包含无副作用的优先级/排序逻辑，Worker 与测试共用。
 */

import type { KLineQueueTask } from './klineFetchQueue.types';

export function isDayKline(klineType: string): boolean {
  return klineType === 'K_DAY';
}

export function calcPriority(activeCode: string, code: string, klineType: string): 0 | 1 | 2 {
  if (isDayKline(klineType) && code === activeCode) return 0;
  if (isDayKline(klineType)) return 1;
  return 2;
}

export function sortQueue(queue: KLineQueueTask[]): KLineQueueTask[] {
  return queue.sort((a, b) => {
    if (a.priority !== b.priority) return a.priority - b.priority;
    return a.enqueuedAt - b.enqueuedAt;
  });
}
