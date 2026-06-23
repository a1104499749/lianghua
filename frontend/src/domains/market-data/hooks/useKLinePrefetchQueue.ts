/**
 * useKLinePrefetchQueue — K 线请求队列 Hook
 *
 * 功能：
 * - 维护一个后台 Web Worker 队列，负责跨股票、跨周期的 K 线预取
 * - 切换股票时，新股票的日线请求插队到队首；其他日线顺延；非日线保持原顺序
 * - Worker 内串行 fetch，不阻塞主线程 UI 渲染
 * - 取回的数据直接写入 React Query cache，供 useKLineQuery 命中
 *
 * 依赖：workers/klineFetchQueue.worker.ts
 */

import { useAppStore } from '@shared/store/useAppStore';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useRef } from 'react';

import type { KLinePeriod } from '../types/KLinePeriod';
import {
  buildKLineQueryKey,
  type KLineQueueMessageFromWorker,
  type KLineQueueTask,
} from '../workers/klineFetchQueue.types';

import { getLoadConfig } from '../config/loadStrategy';

const PROGRESS_ID = 'kline-prefetch-queue';

function createWorker(): Worker {
  return new Worker(new URL('../workers/klineFetchQueue.worker.ts', import.meta.url), {
    type: 'module',
  });
}

function makeTaskId(code: string, klineType: string): string {
  return `${code}__${klineType}__${Date.now()}`;
}

export function useKLinePrefetchQueue(symbol: string | undefined, period: KLinePeriod, adjust: string) {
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
        const { code, klineType, response } = message.payload;
        const key = buildKLineQueryKey(code, klineType, activeAdjust);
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
  }, [qc, activeAdjust, updateProgress, removeProgress, addNotification]);

  // 通知 Worker 当前活跃股票，用于调整队列优先级
  useEffect(() => {
    if (!symbol) return;
    workerRef.current?.postMessage({ type: 'setActiveCode', payload: { code: symbol } });
  }, [symbol]);

  // 股票/周期变化时，把需要的 K 线任务加入队列
  useEffect(() => {
    if (!symbol) return;

    const tasks: KLineQueueTask[] = [];

    // 1) 当前股的日线：最高优先级（允许插队）
    tasks.push({
      id: makeTaskId(symbol, 'K_DAY'),
      code: symbol,
      klineType: 'K_DAY',
      adjust: activeAdjust,
      count: getLoadConfig('K_DAY').initialCount,
      priority: 0,
      enqueuedAt: performance.now(),
    });

    // 2) 当前周期（如果不是日线）：按 FIFO 排队
    if (period !== 'K_DAY') {
      tasks.push({
        id: makeTaskId(symbol, period),
        code: symbol,
        klineType: period,
        adjust: activeAdjust,
        count: getLoadConfig(period).initialCount,
        priority: 2,
        enqueuedAt: performance.now(),
      });
    }

    workerRef.current?.postMessage({ type: 'enqueue', payload: tasks });

    // 切股票时给一次进度提示
    updateProgress(PROGRESS_ID, `${symbol} 加入预取队列…`, 0);
  }, [symbol, period, activeAdjust, updateProgress]);

  // 暴露给外部使用的控制方法
  return useMemo(
    () => ({
      clearQueue: () => workerRef.current?.postMessage({ type: 'clear' }),
      /** 手动为任意股票入队 */
      enqueue: (code: string, klineType: KLinePeriod, count?: number) => {
        const task: KLineQueueTask = {
          id: makeTaskId(code, klineType),
          code,
          klineType,
          adjust: activeAdjust,
          count: count ?? getLoadConfig(klineType).initialCount,
          priority: code === symbol && klineType === 'K_DAY' ? 0 : klineType === 'K_DAY' ? 1 : 2,
          enqueuedAt: performance.now(),
        };
        workerRef.current?.postMessage({ type: 'enqueue', payload: [task] });
      },
    }),
    [activeAdjust, symbol],
  );
}
