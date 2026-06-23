import { describe, expect, it } from 'vitest';
import { calcPriority, sortQueue } from '../klineFetchQueue.logic';
import type { KLineQueueTask } from '../klineFetchQueue.types';

function makeTask(
  code: string,
  klineType: string,
  priority: 0 | 1 | 2,
  enqueuedAt: number,
): KLineQueueTask {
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
  it('当前股日线优先级最高', () => {
    expect(calcPriority('SZ.000725', 'SZ.000725', 'K_DAY')).toBe(0);
  });

  it('其他股票日线优先级次之', () => {
    expect(calcPriority('SZ.000725', 'SH.601138', 'K_DAY')).toBe(1);
  });

  it('非日线请求优先级最低', () => {
    expect(calcPriority('SZ.000725', 'SZ.000725', 'K_1M')).toBe(2);
    expect(calcPriority('SZ.000725', 'SH.601138', 'K_WEEK')).toBe(2);
  });
});

describe('sortQueue', () => {
  it('按优先级排序，同优先级按入队时间 FIFO', () => {
    const tasks: KLineQueueTask[] = [
      makeTask('SH.601138', 'K_DAY', 1, 200), // 其他股日线，后到
      makeTask('SZ.000725', 'K_1M', 2, 50),   // 当前股分钟，最早
      makeTask('SZ.000725', 'K_DAY', 0, 300), // 当前股日线，最后到但应排最前
      makeTask('SH.601138', 'K_DAY', 1, 100), // 其他股日线，先到
      makeTask('SZ.000725', 'K_5M', 2, 150),  // 当前股分钟，次之
    ];

    const sorted = sortQueue([...tasks]);
    const codes = sorted.map((t) => `${t.code}-${t.klineType}`);
    expect(codes).toEqual([
      'SZ.000725-K_DAY',
      'SH.601138-K_DAY',
      'SH.601138-K_DAY',
      'SZ.000725-K_1M',
      'SZ.000725-K_5M',
    ]);
  });
});
