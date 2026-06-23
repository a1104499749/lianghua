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

export function useKLineQuery(params: GetKLineParams | null) {
  const cachePolicy = getCachePolicy(params?.kline_type);
  return useGetKlineApiV1MarketDataKlineGet(params ?? { code: '' }, {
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
