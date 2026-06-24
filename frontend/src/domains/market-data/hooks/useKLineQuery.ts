/**
 * useKLineQuery - React Query hook for K-line data.
 *
 * Container-layer hook: wraps the orval-generated hook with domain typing.
 * Engine and Container layers both consume this hook.
 *
 * Cache key: ['/api/v1/market-data/kline', { code, kline_type, start, end, adjust, count }]
 * （与 orval 生成的 getGetKlineApiV1MarketDataKlineGetQueryKey 完全一致）
 *
 * v3.0 重构：
 * - 使用 orval 生成的 useGetKlineApiV1MarketDataKlineGet，遵循 orval 单一真相源。
 * - 返回类型统一转换为领域类型 KLineResponse，隔离后端 schema 细节。
 * - 保留 keepPreviousData，切股票时图表保留旧数据，避免闪烁。
 *
 * v3.7 L2 修复（K 线拉线日志爆炸）：
 * - count 离散化：连续 count 映射到 4 档（按周期不同）
 * - 配合 L1（useAdaptiveKLineCount 容差）做纵深防御
 * - 即使 L1 失效（用户拖窗口），query key 也不会膨胀
 */

import { useGetKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import type { GetKlineApiV1MarketDataKlineGetParams } from '@infrastructure/api/generated/lianghuaQuantAPI.schemas';
import { keepPreviousData } from '@tanstack/react-query';
import type { KLineResponse } from '../types';

export type GetKLineParams = GetKlineApiV1MarketDataKlineGetParams;

function isKLineResponse(data: unknown): data is KLineResponse {
  if (typeof data !== 'object' || data === null) return false;
  const d = data as Record<string, unknown>;
  return typeof d.code === 'string' && typeof d.kline_type === 'string' && Array.isArray(d.rows);
}

function asKLineResponse(data: unknown): KLineResponse {
  if (!isKLineResponse(data)) {
    throw new Error('Invalid K-line response shape from API');
  }
  return data as KLineResponse;
}

/**
 * 根据周期选择缓存策略：
 * - 高级周期（周/月/季/年）数据量小且稳定，缓存最久
 * - 日线数据量中等，保留 30 分钟避免切换时重拉
 * - 分钟线数据变化快，保留 10 分钟，足够应对短时间切来切去
 */
function getCachePolicy(klineType?: string) {
  if (!klineType) {
    return { staleTime: 60_000, gcTime: 5 * 60_000 };
  }
  if (['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'].includes(klineType)) {
    return { staleTime: 5 * 60_000, gcTime: 60 * 60_000 };
  }
  if (klineType === 'K_DAY') {
    return { staleTime: 2 * 60_000, gcTime: 30 * 60_000 };
  }
  return { staleTime: 30_000, gcTime: 10 * 60_000 };
}

/**
 * v3.7 L2：count 离散化函数
 *
 * 将连续 count 映射到固定档位，大幅减少 React Query key 种类。
 * 4 档/周期足够覆盖 99% 用户场景（视口宽度的 ±25% 抖动都映射到同一档）。
 *
 * 例：日线 count=496/500/503 都映射到 500
 *   → query key 不变 → 命中缓存 → 0 后端请求
 */
function quantizeCount(count: number, period: string | undefined): number {
  if (count === 0) return 0; // 全量模式不过量化
  if (!period) return count;
  // 高级周期：全量
  if (['K_WEEK', 'K_MON', 'K_QUARTER', 'K_YEAR'].includes(period)) {
    return 0;
  }
  // 日线：4 档（200 / 500 / 1000 / 2000）
  if (period === 'K_DAY') {
    if (count <= 300) return 200;
    if (count <= 750) return 500;
    if (count <= 1500) return 1000;
    return 2000;
  }
  // 分钟线：4 档（240 / 500 / 1000 / 3000）
  if (count <= 360) return 240;
  if (count <= 750) return 500;
  if (count <= 2000) return 1000;
  return 3000;
}

export function useKLineQuery(params: GetKLineParams | null) {
  const cachePolicy = getCachePolicy(params?.kline_type);
  // v3.7 L2：count 离散化 + 全量模式传 limit=0
  const queryParams = params
    ? {
        ...params,
        count: quantizeCount(params.count ?? 0, params.kline_type),
        limit: params.count === 0 ? 0 : (params.limit ?? 1000),
      }
    : { code: '' };
  return useGetKlineApiV1MarketDataKlineGet(queryParams, {
    query: {
      enabled: !!params && !!params.code,
      ...cachePolicy,
      placeholderData: keepPreviousData,
      select: (response: unknown) => {
        const resp = asKLineResponse(response);
        return {
          ...resp,
          totalAvailable: resp.totalAvailable ?? resp.rows.length,
        };
      },
    },
  });
}
