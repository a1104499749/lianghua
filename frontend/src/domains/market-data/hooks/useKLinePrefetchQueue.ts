/**
 * useKLinePrefetchQueue — K 线请求队列 Hook
 *
 * 功能：
 * - 维护一个后台 Web Worker 队列，负责跨股票、跨周期的 K 线预取
 * - 当前周期优先级最高（插队到队首），日线次之（常用切换目标），其他常用周期再次
 * - Worker 内串行 fetch，不阻塞主线程 UI 渲染
 * - 取回的数据直接写入 React Query cache，供 useKLineQuery 命中
 *
 * 优先级规则（v2 — 频繁切换周期优化）：
 *   0: 当前活跃周期（用户正在看的，最高优先级）
 *   1: 当前股的日线（常用切换目标，次高优先级）
 *   2: 其他常用周期 / 其余所有周期
 *
 * 缓存键一致性（v3.8）：
 * - 所有 query key 构建统一委托给 ../utils/klineQueryKey.ts
 * - 与 useKLineQuery 使用完全相同的 buildKLineQueryParams，确保 count 离散化、limit、
 *   undefined 字段剥离完全一致，彻底避免预取数据无法命中缓存的问题
 *
 * 依赖：workers/klineFetchQueue.worker.ts
 */

import { useDebounce } from '@shared/hooks/useDebounce';
import { useAppStore } from '@shared/store/useAppStore';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useRef } from 'react';
import { getLoadConfig } from '../config/loadStrategy';
import { COMMON_PERIODS, type KLinePeriod } from '../types/KLinePeriod';
import { buildKLineQueryParams, kLineQueryKey } from '../utils/klineQueryKey';
import type {
  KLineQueueMessageFromWorker,
  KLineQueueTask,
} from '../workers/klineFetchQueue.types';

const PROGRESS_ID = 'kline-prefetch-queue';

function createWorker(): Worker {
  return new Worker(new URL('../workers/klineFetchQueue.worker.ts', import.meta.url), {
    type: 'module',
  });
}

function makeTaskId(code: string, klineType: string): string {
  return `${code}__${klineType}__${Date.now()}`;
}

/**
 * 根据周期和adaptiveCount计算与useKLineQuery完全一致的请求参数
 */
function buildTaskParams(
  code: string,
  klineType: KLinePeriod,
  adjust: string,
  adaptiveCount?: number,
) {
  const loadCfg = getLoadConfig(klineType);
  const rawCount = loadCfg.mode === 'viewport' && adaptiveCount ? adaptiveCount : loadCfg.initialCount;
  const params = buildKLineQueryParams({
    code,
    kline_type: klineType,
    adjust,
    count: rawCount || undefined,
  });
  return { params, rawCount };
}

export function useKLinePrefetchQueue(
  symbol: string | undefined,
  period: KLinePeriod,
  adjust: string,
  adaptiveCount?: number,
) {
  const qc = useQueryClient();
  const updateProgress = useAppStore((s) => s.updateSystemProgress);
  const removeProgress = useAppStore((s) => s.removeSystemProgress);
  const addNotification = useAppStore((s) => s.addNotification);

  const workerRef = useRef<Worker | null>(null);

  const activeAdjust = adjust || 'NONE';

  useEffect(() => {
    if (!workerRef.current) {
      workerRef.current = createWorker();
    }
    return () => {
      workerRef.current?.terminate();
      workerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const worker = workerRef.current;
    if (!worker) return undefined;

    const handler = (event: MessageEvent<KLineQueueMessageFromWorker>) => {
      const message = event.data;

      if (message.type === 'progress') {
        const { code, klineType, status, progress } = message.payload;
        if (status === 'running') {
          updateProgress(PROGRESS_ID, `${code} ${klineType} 加载中…`, Math.max(5, progress * 100));
        } else if (status === 'done') {
          updateProgress(PROGRESS_ID, `${code} ${klineType} 完成`, 100);
          setTimeout(() => removeProgress(PROGRESS_ID), 1500);
        } else if (status === 'failed') {
          removeProgress(PROGRESS_ID);
        }
        return;
      }

      if (message.type === 'complete') {
        const { code, klineType, adjust: taskAdjust, count, start, end, limit, response } = message.payload;
        const keyParams = buildKLineQueryParams({
          code,
          kline_type: klineType,
          adjust: taskAdjust,
          count: count || undefined,
          start,
          end,
          limit,
        });
        const key = kLineQueryKey(keyParams);
        const cachedData = qc.getQueryData(key);
        if (!cachedData) {
          qc.setQueryData(key, {
            ...response,
            totalAvailable: response.totalAvailable ?? response.rows.length,
          });
        }
        return;
      }

      if (message.type === 'error') {
        const { code, klineType, error } = message.payload;
        console.warn(`[KLinePrefetchQueue] ${code} ${klineType} failed: ${error}`);
      }
    };

    worker.addEventListener('message', handler);
    return () => {
      worker.removeEventListener('message', handler);
    };
  }, [qc, updateProgress, removeProgress, addNotification]);

  const debouncedSymbol = useDebounce(symbol, 150);
  useEffect(() => {
    if (!debouncedSymbol) return;
    workerRef.current?.postMessage({ type: 'setActiveCode', payload: { code: debouncedSymbol } });
  }, [debouncedSymbol]);

  useEffect(() => {
    if (!symbol) return;
    workerRef.current?.postMessage({ type: 'setActivePeriod', payload: { klineType: period } });
  }, [period, symbol]);

  useEffect(() => {
    if (!symbol) return;

    const tasks: KLineQueueTask[] = [];

    // 1) 当前周期：最高优先级
    const { params: currentParams } = buildTaskParams(symbol, period, activeAdjust, adaptiveCount);
    const currentKey = kLineQueryKey(currentParams);
    const currentCached = qc.getQueryData(currentKey);
    const currentFetching = qc.isFetching({ queryKey: currentKey });
    if (!currentCached && !currentFetching) {
      tasks.push({
        id: makeTaskId(symbol, period),
        code: symbol,
        klineType: period,
        adjust: activeAdjust,
        count: currentParams.count ?? 0,
        start: currentParams.start,
        end: currentParams.end,
        limit: currentParams.limit,
        priority: 0,
        enqueuedAt: performance.now(),
      });
    }

    // 2) 当前股的日线：次高优先级
    if (period !== 'K_DAY') {
      const { params: dayParams } = buildTaskParams(symbol, 'K_DAY', activeAdjust, adaptiveCount);
      const dayKey = kLineQueryKey(dayParams);
      const dayCached = qc.getQueryData(dayKey);
      const dayFetching = qc.isFetching({ queryKey: dayKey });
      if (!dayCached && !dayFetching) {
        tasks.push({
          id: makeTaskId(symbol, 'K_DAY'),
          code: symbol,
          klineType: 'K_DAY',
          adjust: activeAdjust,
          count: dayParams.count ?? 0,
          start: dayParams.start,
          end: dayParams.end,
          limit: dayParams.limit,
          priority: 1,
          enqueuedAt: performance.now(),
        });
      }
    }

    // 3) 其他常用周期（周/月等）
    for (const commonPeriod of COMMON_PERIODS) {
      if (commonPeriod === 'K_DAY' || commonPeriod === period) continue;

      const { params: commonParams } = buildTaskParams(symbol, commonPeriod, activeAdjust);
      const commonKey = kLineQueryKey(commonParams);
      const commonCached = qc.getQueryData(commonKey);
      const commonFetching = qc.isFetching({ queryKey: commonKey });
      if (!commonCached && !commonFetching) {
        tasks.push({
          id: makeTaskId(symbol, commonPeriod),
          code: symbol,
          klineType: commonPeriod,
          adjust: activeAdjust,
          count: commonParams.count ?? 0,
          start: commonParams.start,
          end: commonParams.end,
          limit: commonParams.limit,
          priority: 2,
          enqueuedAt: performance.now(),
        });
      }
    }

    if (tasks.length > 0) {
      workerRef.current?.postMessage({ type: 'enqueue', payload: tasks });
    }
  }, [symbol, period, activeAdjust, adaptiveCount, qc]);

  return useMemo(
    () => ({
      clearQueue: () => workerRef.current?.postMessage({ type: 'clear' }),
      enqueue: (code: string, klineType: KLinePeriod, count?: number) => {
        const actualRawCount = count ?? getLoadConfig(klineType).initialCount;
        const params = buildKLineQueryParams({
          code,
          kline_type: klineType,
          adjust: activeAdjust,
          count: actualRawCount || undefined,
        });
        const key = kLineQueryKey(params);
        const cached = qc.getQueryData(key);
        const isFetching = qc.isFetching({ queryKey: key });
        if (cached || isFetching) return;

        let priority: 0 | 1 | 2 = 2;
        if (code === symbol && klineType === period) {
          priority = 0;
        } else if (klineType === 'K_DAY') {
          priority = 1;
        }

        const task: KLineQueueTask = {
          id: makeTaskId(code, klineType),
          code,
          klineType,
          adjust: activeAdjust,
          count: params.count ?? 0,
          start: params.start,
          end: params.end,
          limit: params.limit,
          priority,
          enqueuedAt: performance.now(),
        };
        workerRef.current?.postMessage({ type: 'enqueue', payload: [task] });
      },
    }),
    [activeAdjust, symbol, period, qc],
  );
}
