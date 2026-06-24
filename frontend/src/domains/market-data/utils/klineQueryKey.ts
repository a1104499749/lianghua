/**
 * buildKLineQueryParams — 构建与 useKLineQuery 完全一致的请求参数和缓存键
 *
 * 职责单一：确保所有请求 K 线的地方（useKLineQuery、prefetch queue、手动 prefetch）
 * 使用完全相同的参数变换和 query key，避免缓存键不一致导致预取数据无法命中。
 *
 * 变换规则（必须与 useKLineQuery 保持一致）：
 *   1. count 离散化（quantizeCount）：减少 key 种类
 *   2. 添加 limit 参数（rawCount === 0 ? 0 : 1000）
 *   3. 剥离 undefined 字段：避免 {start: undefined} 与 {} 产生不同 key
 */

export interface KLineQueryInput {
  code: string;
  kline_type?: string;
  adjust?: string;
  count?: number;
  start?: string;
  end?: string;
  limit?: number;
}

export interface KLineQueryParams {
  code: string;
  kline_type?: string;
  adjust?: string;
  count?: number;
  start?: string;
  end?: string;
  limit?: number;
}

export function quantizeCount(count: number, period: string | undefined): number {
  if (count === 0) return 0;
  if (!period) return count;
  if (['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'].includes(period)) {
    return 0;
  }
  if (period === 'K_DAY') {
    if (count <= 300) return 200;
    if (count <= 750) return 500;
    if (count <= 1500) return 1000;
    return 2000;
  }
  if (count <= 360) return 240;
  if (count <= 750) return 500;
  if (count <= 2000) return 1000;
  return 3000;
}

function stripUndefined<T extends Record<string, unknown>>(obj: T): Partial<T> {
  const result: Partial<T> = {};
  for (const key of Object.keys(obj) as (keyof T)[]) {
    if (obj[key] !== undefined) {
      result[key] = obj[key];
    }
  }
  return result;
}

export function buildKLineQueryParams(input: KLineQueryInput): KLineQueryParams {
  const rawCount = input.count ?? 0;
  const quantizedCount = quantizeCount(rawCount, input.kline_type);
  const limit = rawCount === 0 ? 0 : (input.limit ?? 1000);
  return stripUndefined({
    code: input.code,
    kline_type: input.kline_type,
    adjust: input.adjust,
    count: quantizedCount,
    start: input.start,
    end: input.end,
    limit,
  }) as KLineQueryParams;
}

export const KLINE_QUERY_KEY_BASE = '/api/v1/market-data/kline' as const;

export function kLineQueryKey(params: KLineQueryParams): readonly unknown[] {
  return [KLINE_QUERY_KEY_BASE, params] as const;
}
