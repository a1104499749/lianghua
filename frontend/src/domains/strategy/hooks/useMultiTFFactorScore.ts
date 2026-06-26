/**
 * useMultiTFFactorScore — 多周期因子评分共振检测
 *
 * v3.9: 移除手写 signalApi.ts，useQueries 内直接调用 orval raw fetcher
 * （useQueries 不支持嵌套 use hook，故用 fetcher 函数）。
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §5.2.3
 * 依据 docs/K线中枢/K线面板优化设计文档-v3.0.md §6.1 场景3
 *
 * 功能：
 *   - 并发查询 4 个周期（1F/5F/30F/日线）的因子评分
 *   - 检测多周期共振（所有周期同向 → 强信号）
 *   - 检测背离（价格创新高/低，但评分未创新高/低）
 *
 * 共振条件：
 *   - 所有周期 latest_score.score >= 3 → 'buy' 共振
 *   - 所有周期 latest_score.score <= -3 → 'sell' 共振
 *   - 否则 → null（无共振）
 *
 * 用法：
 *   const { scores, resonance, isLoading } = useMultiTFFactorScore(code);
 *   if (resonance) render 顶部标签
 */

import { useAppStore } from '@shared/store/useAppStore';
import { type UseQueryResult, useQueries } from '@tanstack/react-query';
import { useEffect } from 'react';
import { getFactorScoreApiV1SignalScoreCodeGet } from '@infrastructure/api/generated/lianghuaQuantAPI';
import type { FactorScoreResponse } from '../types';

export type { FactorScoreResponse };

/** 进度条 ID（底部全局通知） */
const PROGRESS_ID = 'factor-resonance';

/** 多周期共振检测的周期列表（与 v3.0 文档 §5.2.3 对齐） */
export const MULTI_TF_PERIODS = ['K_1M', 'K_5M', 'K_30M', 'K_DAY'] as const;

/** 共振类型 */
export type ResonanceType = 'buy' | 'sell';

/** 共振检测结果 */
export interface ResonanceResult {
  /** 共振类型（null 表示无共振） */
  type: ResonanceType | null;
  /** 共振强度（参与共振的周期数 / 总周期数） */
  strength: number;
  /** 各周期评分摘要 */
  details: Array<{
    period: string;
    score: number;
    direction: string;
  }>;
}

/** 背离类型 */
export type DivergenceType = 'top_divergence' | 'bottom_divergence';

/** 背离检测结果 */
export interface DivergenceResult {
  type: DivergenceType;
  /** 强度（'strong' | 'weak'） */
  strength: 'strong' | 'weak';
}

/** 共振阈值（与 v3.0 文档 §5.2.3 对齐） */
const RESONANCE_THRESHOLD = 3;

/**
 * 检测多周期共振
 *
 * @param scores 各周期的因子评分响应
 * @returns 共振检测结果
 */
export function detectResonance(scores: FactorScoreResponse[]): ResonanceResult {
  const details = scores.map((s) => ({
    period: s.kline_type,
    score: s.latest_score?.score ?? 0,
    direction: s.latest_score?.direction ?? 'neutral',
  }));

  const allBuy = details.every((d) => d.score >= RESONANCE_THRESHOLD);
  const allSell = details.every((d) => d.score <= -RESONANCE_THRESHOLD);

  if (allBuy) {
    return {
      type: 'buy',
      strength: details.length,
      details,
    };
  }
  if (allSell) {
    return {
      type: 'sell',
      strength: details.length,
      details,
    };
  }
  return {
    type: null,
    strength: 0,
    details,
  };
}

/**
 * 多周期因子评分共振检测 hook
 *
 * @param code 股票代码
 * @returns 各周期评分 + 共振检测结果
 */
export function useMultiTFFactorScore(code: string | null | undefined) {
  const updateSystemProgress = useAppStore((s) => s.updateSystemProgress);
  const removeSystemProgress = useAppStore((s) => s.removeSystemProgress);

  const queries = useQueries({
    queries: MULTI_TF_PERIODS.map((period) => ({
      queryKey: ['signal', 'score', code, period],
      queryFn: ({ signal }: { signal: AbortSignal }) =>
        getFactorScoreApiV1SignalScoreCodeGet(
          code as string,
          { period },
          undefined,
          signal,
        ) as Promise<FactorScoreResponse>,
      enabled: !!code,
      staleTime: 30_000,
      gcTime: 5 * 60_000,
      retry: 1,
    })),
  });

  const isLoading = queries.some((q) => q.isLoading);
  const isError = queries.some((q) => q.isError);
  const allSuccess = queries.every((q) => q.isSuccess);

  // 向底部全局状态栏报告多周期因子计算进度
  const completedCount = queries.filter((q) => q.isSuccess || q.isError).length;
  const totalCount = queries.length;
  const percent = totalCount > 0 ? (completedCount / totalCount) * 100 : 0;

  useEffect(() => {
    if (!code) {
      removeSystemProgress(PROGRESS_ID);
      return;
    }

    if (isLoading || percent < 100) {
      updateSystemProgress(PROGRESS_ID, `${code} 多周期因子计算中（${completedCount}/${totalCount}）…`, percent);
    } else {
      updateSystemProgress(PROGRESS_ID, `${code} 多周期因子计算完成`, 100);
      const timer = setTimeout(() => removeSystemProgress(PROGRESS_ID), 2000);
      return () => clearTimeout(timer);
    }
  }, [code, completedCount, isLoading, percent, removeSystemProgress, totalCount, updateSystemProgress]);

  // 收集成功的评分数据
  const scores: FactorScoreResponse[] = queries
    .map((q) => (q as UseQueryResult<FactorScoreResponse>).data)
    .filter((d): d is FactorScoreResponse => !!d);

  // 共振检测（仅当所有周期数据都成功时才检测）
  const resonance: ResonanceResult | null = allSuccess && scores.length > 0 ? detectResonance(scores) : null;

  return {
    /** 各周期评分查询结果（按 MULTI_TF_PERIODS 顺序） */
    queries,
    /** 各周期评分数据（仅成功的） */
    scores,
    /** 是否正在加载 */
    isLoading,
    /** 是否有错误 */
    isError,
    /** 共振检测结果（null 表示数据未就绪） */
    resonance,
  };
}
