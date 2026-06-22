/**
 * useTieredKLineFetch — K 线分层异步预取 Hook
 *
 * 1. 当股票代码变化时，先查询该股票已有的未完成/已完成任务，恢复进度；
 * 2. 无未完成任务时，提交新的分层预取任务（日线立即返回 + 分钟后台拉取）；
 * 3. 后台按年度分段拉取分钟数据，通过 useAppStore.systemProgress 暴露进度；
 * 4. 网络中断时保留任务 ID，采用指数退避重试，恢复后继续轮询；
 * 5. 完成后通知 React Query 刷新对应周期缓存。
 *
 * v3.0 重构：使用 orval 生成的 API 函数替代手写 klineApi。
 */
import { useAppStore } from '@shared/store/useAppStore';
import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef } from 'react';

import {
  fetchTieredKlineApiV1MarketDataKlineFetchTieredPost,
  getFetchProgressApiV1MarketDataKlineFetchProgressTaskIdGet,
  listFetchTasksByCodeApiV1MarketDataKlineFetchTasksCodeGet,
} from '@infrastructure/api/generated/lianghuaQuantAPI';

const PROGRESS_ID = 'kline-fetch';
const POLL_INTERVAL_MS = 1500;
const MAX_POLL_INTERVAL_MS = 15000;

interface FetchProgressResponse {
  progress: number;
  status: 'pending' | 'running' | 'done' | 'failed';
  message: string;
  error?: string;
}

interface FetchTaskResponse {
  task_id: string;
  status: string;
  progress: number;
}

interface FetchTasksResponse {
  tasks: FetchTaskResponse[];
}

function asFetchProgress(data: unknown): FetchProgressResponse {
  const d = data as FetchProgressResponse;
  return {
    progress: typeof d.progress === 'number' ? d.progress : 0,
    status: d.status ?? 'running',
    message: d.message ?? '',
    error: d.error,
  };
}

function asFetchTasks(data: unknown): FetchTasksResponse {
  const d = data as FetchTasksResponse;
  return { tasks: Array.isArray(d?.tasks) ? d.tasks : [] };
}

function asFetchTask(data: unknown): FetchTaskResponse {
  const d = data as FetchTaskResponse;
  return {
    task_id: typeof d?.task_id === 'string' ? d.task_id : '',
    status: typeof d?.status === 'string' ? d.status : 'pending',
    progress: typeof d?.progress === 'number' ? d.progress : 0,
  };
}

export function useTieredKLineFetch(symbol: string | undefined) {
  const qc = useQueryClient();
  const updateProgress = useAppStore((s) => s.updateSystemProgress);
  const removeProgress = useAppStore((s) => s.removeSystemProgress);
  const addNotification = useAppStore((s) => s.addNotification);

  const activeTaskRef = useRef<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollIntervalRef = useRef<number>(POLL_INTERVAL_MS);
  const consecutiveErrorsRef = useRef<number>(0);

  const stopPolling = useCallback(() => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const startPolling = useCallback(
    (taskId: string, taskSymbol: string, cancelledRef: { current: boolean }) => {
      stopPolling();
      activeTaskRef.current = taskId;
      pollIntervalRef.current = POLL_INTERVAL_MS;
      consecutiveErrorsRef.current = 0;

      const tick = async () => {
        if (cancelledRef.current || activeTaskRef.current !== taskId) return;
        try {
          const resp = await getFetchProgressApiV1MarketDataKlineFetchProgressTaskIdGet(taskId);
          const progress = asFetchProgress(resp);
          consecutiveErrorsRef.current = 0;
          pollIntervalRef.current = POLL_INTERVAL_MS;

          if (cancelledRef.current || activeTaskRef.current !== taskId) return;

          const percent = Math.max(10, Math.min(100, progress.progress * 100));
          updateProgress(PROGRESS_ID, `${taskSymbol} ${progress.message}`, progress.status === 'done' ? 100 : percent);

          if (progress.status === 'done') {
            stopPolling();
            activeTaskRef.current = null;
            // 修复瓶颈 3：分钟数据预取完成时只刷新分钟线 cache，不 invalidate 日线
            // 日线数据未变化，无需重拉；后端已把分钟数据写入 SQLite，useKLineQuery 会自动命中
            qc.invalidateQueries({ queryKey: ['kline', taskSymbol, 'K_1M'] });
            setTimeout(() => removeProgress(PROGRESS_ID), 3000);
            return;
          }
          if (progress.status === 'failed') {
            stopPolling();
            activeTaskRef.current = null;
            addNotification({
              type: 'error',
              title: 'K线加载失败',
              message: progress.error || `${taskSymbol} 分钟数据预取失败`,
            });
            return;
          }
        } catch (_e) {
          consecutiveErrorsRef.current += 1;
          // 指数退避：网络中断时延长轮询间隔，避免频繁请求
          pollIntervalRef.current = Math.min(
            MAX_POLL_INTERVAL_MS,
            POLL_INTERVAL_MS * 2 ** Math.min(consecutiveErrorsRef.current, 5),
          );
          updateProgress(
            PROGRESS_ID,
            `${taskSymbol} K线进度同步中断，${pollIntervalRef.current / 1000}s 后重试…`,
            Math.max(10, 100 - consecutiveErrorsRef.current * 10),
          );
        }
        // 递归调度下一次轮询，动态间隔
        if (!cancelledRef.current && activeTaskRef.current === taskId) {
          timerRef.current = setTimeout(() => {
            void tick();
          }, pollIntervalRef.current);
        }
      };

      void tick();
    },
    [addNotification, qc, removeProgress, stopPolling, updateProgress],
  );

  useEffect(() => {
    if (!symbol) {
      stopPolling();
      activeTaskRef.current = null;
      return;
    }

    const cancelledRef = { current: false };

    const start = async () => {
      try {
        // 修复瓶颈 4：先检查 RQ cache 是否已有该股票的有效数据
        // 如果日线 cache 还在 staleTime 内，跳过 tiered fetch 流程，避免不必要的请求
        const existingKDay = qc.getQueryData<{ rows: unknown[] }>(['kline', symbol, 'K_DAY']);
        if (existingKDay && existingKDay.rows && existingKDay.rows.length > 0) {
          // cache 命中，无需走 tiered fetch
          return;
        }

        updateProgress(PROGRESS_ID, `${symbol} 检查数据加载状态…`, 0);

        // 1. 先查询该股票是否有未完成的任务（应用重启/页面刷新后恢复）
        const tasksResp = await listFetchTasksByCodeApiV1MarketDataKlineFetchTasksCodeGet(symbol);
        const { tasks } = asFetchTasks(tasksResp);
        if (cancelledRef.current) return;

        const running = tasks.find((t) => t.status === 'running' || t.status === 'pending');
        const latestDone = tasks.find((t) => t.status === 'done');

        if (running) {
          updateProgress(PROGRESS_ID, `${symbol} 恢复分钟数据加载…`, running.progress * 100);
          startPolling(running.task_id, symbol, cancelledRef);
          return;
        }

        if (latestDone) {
          // 修复瓶颈 3：已有 done 任务时不主动 invalidate，避免触发多周期重拉
          // 日线数据由 useKLineQuery 自行从后端 SQLite 拉取（缓存命中时 < 100ms）
          updateProgress(PROGRESS_ID, `${symbol} 分钟数据已加载`, 100);
          setTimeout(() => removeProgress(PROGRESS_ID), 2000);
          return;
        }

        // 2. 无历史任务：提交新的分层预取
        updateProgress(PROGRESS_ID, `${symbol} 日线加载中…`, 0);
        const taskResp = await fetchTieredKlineApiV1MarketDataKlineFetchTieredPost({
          code: symbol,
          kline_type: 'K_1M',
          adjust: 'QFQ',
        });
        const task = asFetchTask(taskResp);
        if (cancelledRef.current) return;

        // 修复瓶颈 1：移除 setQueryData — queryKey 与 useKLineQuery 实际 key 不匹配，
        // 且 start/end/adjust/count 是动态的，硬编码 key 永远不会命中。
        // 日线数据由 useKLineQuery 直接从后端 SQLite 拉取（缓存命中时 4-88ms）。
        // fetchTiered 的职责是触发后端预取分钟数据，而非向前端注入日线 cache。

        updateProgress(PROGRESS_ID, `${symbol} 日线已就绪，分钟数据后台加载中…`, 10);
        startPolling(task.task_id, symbol, cancelledRef);
      } catch (e) {
        updateProgress(PROGRESS_ID, `${symbol} K线预取失败`, 0);
        addNotification({
          type: 'error',
          title: 'K线加载失败',
          message: e instanceof Error ? e.message : '未知错误',
        });
      }
    };

    void start();

    return () => {
      cancelledRef.current = true;
      stopPolling();
    };
  }, [symbol, qc, updateProgress, removeProgress, addNotification, startPolling, stopPolling]);
}
