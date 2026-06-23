import { describe, expect, it } from 'vitest';
import { calcPriority, sortQueue } from '../klineFetchQueue.logic';
import type { KLineQueueTask } from '../klineFetchQueue.types';

function makeTask(code: string, klineType: string, priority: 0 | 1 | 2, enqueuedAt: number): KLineQueueTask {
  return {
    id: `${code}-${klineType}-${enqueuedAt}`,
    code,
    klineType,
    adjust: 'QFQ',
    count: 1000,
    priority,
    enqueuedAt,
  };
}

describe('calcPriority', () => {
  it('当前周期优先级最高（无论什么周期）', () => {
    // 当前股 + 当前周期 = 0
    expect(calcPriority('SZ.000725', 'K_1M', 'SZ.000725', 'K_1M')).toBe(0);
    expect(calcPriority('SZ.000725', 'K_DAY', 'SZ.000725', 'K_DAY')).toBe(0);
    expect(calcPriority('SZ.000725', 'K_WEEK', 'SZ.000725', 'K_WEEK')).toBe(0);
  });

  it('当前股日线优先级次之（非当前周期时）', () => {
    // 当前股 + 日线 + 日线不是当前周期 = 1
    expect(calcPriority('SZ.000725', 'K_1M', 'SZ.000725', 'K_DAY')).toBe(1);
    expect(calcPriority('SZ.000725', 'K_WEEK', 'SZ.000725', 'K_DAY')).toBe(1);
  });

  it('其他股票日线优先级为 2', () => {
    expect(calcPriority('SZ.000725', 'K_DAY', 'SH.601138', 'K_DAY')).toBe(2);
  });

  it('非日线且非当前周期的请求优先级最低', () => {
    expect(calcPriority('SZ.000725', 'K_DAY', 'SZ.000725', 'K_1M')).toBe(2);
    expect(calcPriority('SZ.000725', 'K_DAY', 'SH.601138', 'K_WEEK')).toBe(2);
  });
});

describe('sortQueue', () => {
  it('按优先级排序，同优先级按入队时间 FIFO', () => {
    const tasks: KLineQueueTask[] = [
      makeTask('SH.601138', 'K_DAY', 2, 200), // 其他股日线，后到
      makeTask('SZ.000725', 'K_DAY', 1, 50), // 当前股日线，最早
      makeTask('SZ.000725', 'K_1M', 0, 300), // 当前周期（1分钟），最后到但应排最前
      makeTask('SH.601138', 'K_WEEK', 2, 100), // 其他股周线，先到
      makeTask('SZ.000725', 'K_5M', 2, 150), // 当前股5分钟，次之
    ];

    const sorted = sortQueue([...tasks]);
    const codes = sorted.map((t) => `${t.code}-${t.klineType}`);
    expect(codes).toEqual([
      'SZ.000725-K_1M',     // priority 0
      'SZ.000725-K_DAY',    // priority 1
      'SH.601138-K_WEEK',   // priority 2, enqueuedAt 100
      'SZ.000725-K_5M',     // priority 2, enqueuedAt 150
      'SH.601138-K_DAY',    // priority 2, enqueuedAt 200
    ]);
  });
});
