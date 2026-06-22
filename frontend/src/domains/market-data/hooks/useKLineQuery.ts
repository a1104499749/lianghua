/**
 * useKLineQuery - React Query hook for K-line data.
 *
 * Container-layer hook: wraps the orval-generated hook with domain typing.
 * Engine and Container layers both consume this hook.
 *
 * Cache key: ['kline', code, kline_type, start, end, adjust, count]
 *
 * v3.0 重构：
 * - 使用 orval 生成的 useGetKlineApiV1MarketDataKlineGet，遵循 orval 单一真相源。
 * - 返回类型统一转换为领域类型 KLineResponse，隔离后端 schema 细节。
 * - 保留 keepPreviousData，切股票时图表保留旧数据，避免闪烁。
 */
import { keepPreviousData } from '@tanstack/react-query';
import { useGetKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import type { GetKlineApiV1MarketDataKlineGetParams } from '@infrastructure/api/generated/lianghuaQuantAPI.schemas';
import type { KLineResponse } from '../types';

export type GetKLineParams = GetKlineApiV1MarketDataKlineGetParams;

function isKLineResponse(data: unknown): data is KLineResponse {
  if (typeof data !== 'object' || data === null) return false;
  const d = data as Record<string, unknown>;
  return (
    typeof d.code === 'string' &&
    typeof d.kline_type === 'string' &&
    Array.isArray(d.rows)
  );
}

function asKLineResponse(data: unknown): KLineResponse {
  if (!isKLineResponse(data)) {
    throw new Error('Invalid K-line response shape from API');
  }
  return data as KLineResponse;
}

export function useKLineQuery(params: GetKLineParams | null) {
  return useGetKlineApiV1MarketDataKlineGet(
    params ?? { code: '' },
    {
      query: {
        enabled: !!params && !!params.code,
        staleTime: 60_000, // 1 minute for intraday, longer for daily
        gcTime: 5 * 60_000,
        placeholderData: keepPreviousData, // ✅ 切股票/切周期时保留旧数据，图表不闪烁
        select: (response: unknown) => asKLineResponse(response),
      },
    },
  );
}
