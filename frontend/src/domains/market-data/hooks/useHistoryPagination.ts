/**
 * useHistoryPagination - 历史数据分页加载 Hook
 *
 * 负责左翻页（加载更早数据）和右翻页（加载更新数据），
 * 抽离自 KLineChartContainer 的内联 handleLoadEarlier/handleLoadLater 逻辑。
 *
 * 设计：
 * - 调用 orval 生成的 getKlineApiV1MarketDataKlineGet 请求数据
 * - 调用 mergeKLineData() 拼接数据（position='prepend' | 'append'）
 * - 通过 onDataMerged 回调返回拼接后的数据给 Container
 * - hasMoreEarlier/hasMoreLater 追踪是否还有更多数据
 * - loadingRef 防止并发请求
 */

import { getKlineApiV1MarketDataKlineGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { KLineDataPoint } from '../types';
import type { KLinePeriod } from '../types/KLinePeriod';
import { mergeKLineData } from './useViewportExpansion';

export interface UseHistoryPaginationParams {
  /** 股票代码，如 "SH.600000" */
  code: string;
  /** K线周期 */
  period: KLinePeriod;
  /** 复权类型 */
  adjust: 'NONE' | 'QFQ' | 'HFQ';
  /** 当前已合并的数据（用于计算边界时间） */
  mergedData: KLineDataPoint[];
  /** 单次加载条数（默认 500） */
  expandSize?: number;
  /**
   * 数据拼接完成回调
   * - 接收拼接后的完整数据
   * - Container 通过此回调更新 mergedData state
   */
  onDataMerged?: (merged: KLineDataPoint[]) => void;
}

/**
 * loadEarlier 回调函数签名
 * - anchorTime: 当前数据的最早时间，用于请求此时间之前的数据
 */
export type LoadEarlierCallback = (anchorTime: string | number) => Promise<KLineDataPoint[] | null>;

/**
 * loadLater 回调函数签名
 * - anchorTime: 当前数据的最晚时间，用于请求此时间之后的数据
 */
export type LoadLaterCallback = (anchorTime: string | number) => Promise<KLineDataPoint[] | null>;

export interface UseHistoryPaginationResult {
  /** 是否正在加载更早数据 */
  isLoadingEarlier: boolean;
  /** 是否正在加载更新数据 */
  isLoadingLater: boolean;
  /** 是否还有更早数据（上次加载返回 0 条 = 无更多） */
  hasMoreEarlier: boolean;
  /** 是否还有更新数据 */
  hasMoreLater: boolean;
  /** 主动触发加载更早数据（接受 anchorTime 参数） */
  loadEarlier: LoadEarlierCallback;
  /** 主动触发加载更新数据（接受 anchorTime 参数） */
  loadLater: LoadLaterCallback;
}

export function useHistoryPagination(params: UseHistoryPaginationParams): UseHistoryPaginationResult {
  const { code, period, adjust, mergedData, expandSize = 500, onDataMerged } = params;

  const [isLoadingEarlier, setIsLoadingEarlier] = useState(false);
  const [isLoadingLater, setIsLoadingLater] = useState(false);
  const [hasMoreEarlier, setHasMoreEarlier] = useState(true);
  const [hasMoreLater, setHasMoreLater] = useState(true);

  // 防止并发请求
  const loadingRef = useRef(false);

  // 切换股票/周期/复权时重置分页状态，避免旧周期状态残留
  useEffect(() => {
    setIsLoadingEarlier(false);
    setIsLoadingLater(false);
    setHasMoreEarlier(true);
    setHasMoreLater(true);
    loadingRef.current = false;
  }, [code, period, adjust]);

  /**
   * 加载更早数据
   * @param anchorTime - 当前数据的最早时间，请求此时间之前的数据
   */
  const loadEarlier: LoadEarlierCallback = useCallback(
    async (anchorTime: string | number) => {
      if (loadingRef.current) return null;
      if (!hasMoreEarlier) return null;

      loadingRef.current = true;
      setIsLoadingEarlier(true);

      try {
        const resp = await getKlineApiV1MarketDataKlineGet({
          code,
          kline_type: period,
          adjust,
          end: String(anchorTime),
          count: expandSize,
        });

        const rows = (resp as { rows: KLineDataPoint[] }).rows;

        if (rows.length === 0) {
          setHasMoreEarlier(false);
          return null;
        }

        const newMerged = mergeKLineData(mergedData, rows, 'prepend');
        onDataMerged?.(newMerged);
        return rows;
      } catch (e) {
        console.warn('[useHistoryPagination] loadEarlier failed:', e);
        return null;
      } finally {
        setIsLoadingEarlier(false);
        loadingRef.current = false;
      }
    },
    [code, period, adjust, mergedData, expandSize, hasMoreEarlier, onDataMerged],
  );

  /**
   * 加载更新数据
   * @param anchorTime - 当前数据的最晚时间，请求此时间之后的数据
   */
  const loadLater: LoadLaterCallback = useCallback(
    async (anchorTime: string | number) => {
      if (loadingRef.current) return null;
      if (!hasMoreLater) return null;

      loadingRef.current = true;
      setIsLoadingLater(true);

      try {
        const resp = await getKlineApiV1MarketDataKlineGet({
          code,
          kline_type: period,
          adjust,
          start: String(anchorTime),
          count: expandSize,
        });

        const rows = (resp as { rows: KLineDataPoint[] }).rows;

        if (rows.length === 0) {
          setHasMoreLater(false);
          return null;
        }

        const newMerged = mergeKLineData(mergedData, rows, 'append');
        onDataMerged?.(newMerged);
        return rows;
      } catch (e) {
        console.warn('[useHistoryPagination] loadLater failed:', e);
        return null;
      } finally {
        setIsLoadingLater(false);
        loadingRef.current = false;
      }
    },
    [code, period, adjust, mergedData, expandSize, hasMoreLater, onDataMerged],
  );

  return {
    isLoadingEarlier,
    isLoadingLater,
    hasMoreEarlier,
    hasMoreLater,
    loadEarlier,
    loadLater,
  };
}
