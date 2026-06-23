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
 * 依赖：workers/klineFetchQueue.worker.ts
 */

import { useDebounce } from '@shared/hooks/useDebounce';
import { useAppStore } from '@shared/store/useAppStore';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useRef } from 'react';
import { getLoadConfig } from '../config/loadStrategy';
import { COMMON_PERIODS, type KLinePeriod } from '../types/KLinePeriod';
import {
  buildKLineQueryKey,
  type KLineQueueMessageFromWorker,
  type KLineQueueTask,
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

  // 只在 mount 时初始化一次 Worker，并在 unmount 时 terminate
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
        const { code, klineType, adjust, count, start, end, response } = message.payload;
        const key = buildKLineQueryKey({
          code,
          kline_type: klineType,
          adjust,
          count: count > 0 ? count : undefined,
          start,
          end,
        });
        // Worker 返回的是 API 原始 shape；写入 cache 供 useKLineQuery 命中
        qc.setQueryData(key, response);
        return;
      }

      if (message.type === 'error') {
        const { code, klineType, error } = message.payload;
        // 失败时不弹大量通知，仅保留日志；由 useKLineQuery 自身重试兜底
        // eslint-disable-next-line no-console
        console.warn(`[KLinePrefetchQueue] ${code} ${klineType} failed: ${error}`);
        addNotification({
          type: 'warning',
          title: 'K 线预取失败',
          message: `${code} ${klineType}: ${error}`,
        });
      }
    };

    worker.addEventListener('message', handler);
    return () => {
      worker.removeEventListener('message', handler);
    };
  }, [qc, updateProgress, removeProgress, addNotification]);

  // 通知 Worker 当前活跃股票，用于调整队列优先级
  // 优化：150ms 去抖，快速切换股票时避免频繁重排队列
  const debouncedSymbol = useDebounce(symbol, 150);
  useEffect(() => {
    if (!debouncedSymbol) return;
    workerRef.current?.postMessage({ type: 'setActiveCode', payload: { code: debouncedSymbol } });
  }, [debouncedSymbol]);

  // 通知 Worker 当前活跃周期，用于调整队列优先级
  // 周期变化时，把新周期的任务移到队首
  useEffect(() => {
    if (!symbol) return;
    workerRef.current?.postMessage({ type: 'setActivePeriod', payload: { klineType: period } });
  }, [period, symbol]);

  // 股票/周期变化时，把需要的 K 线任务加入队列
  useEffect(() => {
    if (!symbol) return;

    const tasks: KLineQueueTask[] = [];

    // 1) 当前周期：最高优先级（用户正在看的）
    //    使用 adaptiveCount 与 useKLineQuery 保持一致，确保缓存键匹配
    const currentLoadCfg = getLoadConfig(period);
    const currentCount =
      currentLoadCfg.mode === 'viewport' && adaptiveCount
        ? adaptiveCount
        : currentLoadCfg.initialCount;
    const currentKey = buildKLineQueryKey({
      code: symbol,
      kline_type: period,
      adjust: activeAdjust,
      count: currentCount,
    });
    const currentCached = qc.getQueryData(currentKey);
    const currentFetching = qc.isFetching({ queryKey: currentKey });
    if (!currentCached && !currentFetching) {
      tasks.push({
        id: makeTaskId(symbol, period),
        code: symbol,
        klineType: period,
        adjust: activeAdjust,
        count: currentCount,
        priority: 0,
        enqueuedAt: performance.now(),
      });
    }

    // 2) 当前股的日线：次高优先级（常用切换目标）
    //    跳过：当前周期就是日线的情况（已在上面处理）
    if (period !== 'K_DAY') {
      // 使用 adaptiveCount 与 useKLineQuery 保持一致，确保缓存键匹配
      const dayCount = adaptiveCount ?? getLoadConfig('K_DAY').initialCount;
      const dayKey = buildKLineQueryKey({
        code: symbol,
        kline_type: 'K_DAY',
        adjust: activeAdjust,
        count: dayCount,
      });
      const dayCached = qc.getQueryData(dayKey);
      const dayFetching = qc.isFetching({ queryKey: dayKey });
      if (!dayCached && !dayFetching) {
        tasks.push({
          id: makeTaskId(symbol, 'K_DAY'),
          code: symbol,
          klineType: 'K_DAY',
          adjust: activeAdjust,
          count: dayCount,
          priority: 1,
          enqueuedAt: performance.now(),
        });
      }
    }

    // 3) 其他常用周期（周/月等）：中优先级，切换时秒开
    //    跳过：日线（已在上面处理）和当前周期（已在上面处理）
    for (const commonPeriod of COMMON_PERIODS) {
      if (commonPeriod === 'K_DAY' || commonPeriod === period) continue;

      const commonKey = buildKLineQueryKey({
        code: symbol,
        kline_type: commonPeriod,
        adjust: activeAdjust,
        count: getLoadConfig(commonPeriod).initialCount,
      });
      const commonCached = qc.getQueryData(commonKey);
      const commonFetching = qc.isFetching({ queryKey: commonKey });
      if (!commonCached && !commonFetching) {
        tasks.push({
          id: makeTaskId(symbol, commonPeriod),
          code: symbol,
          klineType: commonPeriod,
          adjust: activeAdjust,
          count: getLoadConfig(commonPeriod).initialCount,
          priority: 2,
          enqueuedAt: performance.now(),
        });
      }
    }

    if (tasks.length > 0) {
      workerRef.current?.postMessage({ type: 'enqueue', payload: tasks });
      // 切股票时给一次进度提示
      updateProgress(PROGRESS_ID, `${symbol} 加入预取队列…`, 0);
    }
  }, [symbol, period, activeAdjust, adaptiveCount, updateProgress, qc]);

  // 暴露给外部使用的控制方法
  return useMemo(
    () => ({
      clearQueue: () => workerRef.current?.postMessage({ type: 'clear' }),
      /** 手动为任意股票入队（已存在缓存或正在 fetch 则跳过） */
      enqueue: (code: string, klineType: KLinePeriod, count?: number) => {
        const actualCount = count ?? getLoadConfig(klineType).initialCount;
        const key = buildKLineQueryKey({
          code,
          kline_type: klineType,
          adjust: activeAdjust,
          count: actualCount,
        });
        // 入队前检查：已有数据或正在 fetch 则跳过，避免重复请求
        const cached = qc.getQueryData(key);
        const isFetching = qc.isFetching({ queryKey: key });
        if (cached || isFetching) return;

        // 优先级：当前股+当前周期 0，当前股日线 1，其他 2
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
          count: actualCount,
          priority,
          enqueuedAt: performance.now(),
        };
        workerRef.current?.postMessage({ type: 'enqueue', payload: [task] });
      },
    }),
    [activeAdjust, symbol, period, qc],
  );
}
